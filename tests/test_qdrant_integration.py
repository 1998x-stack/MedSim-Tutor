"""Real Qdrant transport test with deterministic vectors, not a real model benchmark."""

import os
import time

import httpx
import pytest

from medsim.retrieval.models import RetrievalError, Vector
from medsim.retrieval.qdrant import QdrantIndex
from medsim.retrieval.service import RetrievalService
from test_retrieval import release_fixture

pytestmark = pytest.mark.skipif(
    os.environ.get("MEDSIM_TEST_QDRANT") != "1", reason="requires dedicated Qdrant instance",
)


class FixtureEmbedder:
    fingerprint = "fixture-vector-v1"
    dimension = 2

    def encode(self, texts):
        return [Vector((1.0, 0.1), {1: 1.0}) if "蓝色" in text
                else Vector((0.1, 1.0), {2: 1.0}) for text in texts]


def test_real_qdrant_build_search_rebuild():
    release = release_fixture()
    with httpx.Client(base_url="http://127.0.0.1:6333", timeout=10, trust_env=False) as client:
        for _ in range(30):
            try:
                if client.get("/readyz").status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(1)
        else:
            pytest.fail("Qdrant not ready")
        index = QdrantIndex(client, FixtureEmbedder())
        path = "/collections/" + index.collection(release)
        try:
            index.build(release)
            index.build(release)
            service = RetrievalService(lambda _: release, index)
            for mode in ("dense", "sparse", "hybrid"):
                hits = service.search(release.scope, "蓝色", mode, 3)
                assert hits[0].unit["unit_id"] == "0"
            client.delete(path).raise_for_status()
            with pytest.raises(RetrievalError):
                service.search(release.scope, "蓝色", "hybrid")
        finally:
            response = client.delete(path)
            assert response.status_code in {200, 404}
