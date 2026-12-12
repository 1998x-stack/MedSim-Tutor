"""Qdrant REST transport using named dense/sparse vectors and immutable release collections."""

import math
from hashlib import sha256
from uuid import NAMESPACE_URL, uuid5

import httpx

from medsim.retrieval.models import Embedder, Release, RetrievalError, Vector


class QdrantIndex:
    """Store only opaque IDs/vectors; canonical content is always loaded from PostgreSQL."""

    def __init__(self, client: httpx.Client, embedder: Embedder):
        self.client = client
        self.embedder = embedder

    def collection(self, release: Release) -> str:
        identity = (
            f"{release.scope.course_id}:{release.scope.version}:{release.revision}:"
            f"{release.digest}:{self.embedder.fingerprint}:{self.embedder.dimension}"
        )
        return "medsim_syn_" + sha256(identity.encode()).hexdigest()

    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        try:
            response = self.client.request(method, path, json=body)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict) or data.get("status") != "ok":
                raise RetrievalError("Qdrant response invalid")
            return data
        except (httpx.HTTPError, ValueError) as exc:
            raise RetrievalError("Qdrant request failed") from exc

    def _filter(self, release: Release) -> dict:
        fields = {
            "course_id": release.scope.course_id, "course_version": release.scope.version,
            "simulation_only": True, "release_revision": release.revision,
            "snapshot_sha256": release.digest, "model": self.embedder.fingerprint,
        }
        return {"must": [{"key": key, "match": {"value": value}} for key, value in fields.items()]}

    @staticmethod
    def _sparse(vector: Vector) -> dict:
        ordered = sorted(vector.sparse.items())
        return {"indices": [k for k, _ in ordered], "values": [v for _, v in ordered]}

    def _point_id(self, release: Release, unit_id: str) -> str:
        return str(uuid5(NAMESPACE_URL, self.collection(release) + "/" + unit_id))

    def _verify_complete(self, release: Release) -> None:
        path = f"/collections/{self.collection(release)}/points/count"
        result = self._request("POST", path, {"filter": self._filter(release), "exact": True})
        if result.get("result", {}).get("count") != len(release.units):
            raise RetrievalError("release index absent or incomplete")

    def build(self, release: Release) -> None:
        """Build/retry one release-model generation; never delete other collections."""
        name = self.collection(release)
        path = f"/collections/{name}"
        try:
            check = self.client.get(path)
        except httpx.HTTPError as exc:
            raise RetrievalError("Qdrant unavailable") from exc
        if check.status_code == 404:
            self._request("PUT", path, {
                "vectors": {"dense": {"size": self.embedder.dimension, "distance": "Cosine"}},
                "sparse_vectors": {"sparse": {}},
            })
        elif check.status_code != 200:
            raise RetrievalError("cannot inspect Qdrant collection")
        fields = {item["key"]: item["match"]["value"] for item in self._filter(release)["must"]}
        for start in range(0, len(release.units), 16):
            batch = release.units[start:start + 16]
            vectors = self.embedder.encode([unit["content"] for unit in batch])
            if len(vectors) != len(batch):
                raise RetrievalError("embedding batch size mismatch")
            points = []
            for unit, vector in zip(batch, vectors, strict=True):
                vector.validate(self.embedder.dimension)
                named = {"dense": list(vector.dense)}
                if vector.sparse:
                    named["sparse"] = self._sparse(vector)
                points.append({
                    "id": self._point_id(release, unit["unit_id"]), "vector": named,
                    "payload": {**fields, "unit_id": unit["unit_id"]},
                })
            self._request("PUT", path + "/points?wait=true", {"points": points})
        self._verify_complete(release)

    def search(self, release: Release, query: str, limit: int, channel: str) -> list[tuple[str, float]]:
        """Query one channel and reject unexpected IDs; no Qdrant content is trusted."""
        self._verify_complete(release)
        vectors = self.embedder.encode([query])
        if len(vectors) != 1:
            raise RetrievalError("query embedding count mismatch")
        vector = vectors[0]
        vector.validate(self.embedder.dimension)
        if channel == "sparse" and not vector.sparse:
            return []
        if channel not in {"dense", "sparse"}:
            raise RetrievalError("invalid retrieval channel")
        result = self._request(
            "POST", f"/collections/{self.collection(release)}/points/query",
            {"query": list(vector.dense) if channel == "dense" else self._sparse(vector),
             "using": channel, "filter": self._filter(release), "limit": limit,
             "with_payload": True, "with_vector": False},
        )
        expected = {unit["unit_id"] for unit in release.units}
        hits = []
        try:
            for point in result["result"]["points"]:
                unit = point["payload"]["unit_id"]
                score = float(point["score"])
                if (
                    unit not in expected or str(point["id"]) != self._point_id(release, unit)
                    or not math.isfinite(score)
                    or any(point["payload"].get(item["key"]) != item["match"]["value"]
                           for item in self._filter(release)["must"])
                ):
                    raise RetrievalError("unexpected point outside release")
                hits.append((unit, score))
        except (KeyError, TypeError, ValueError) as exc:
            raise RetrievalError("invalid search response") from exc
        if len({unit for unit, _ in hits}) != len(hits) or len(hits) > limit:
            raise RetrievalError("invalid result cardinality")
        return hits
