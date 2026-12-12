"""Retrieve from current release, then revalidate authority before returning evidence."""

from collections.abc import Callable

from medsim.retrieval.models import Hit, Release, RetrievalError, Scope
from medsim.retrieval.qdrant import QdrantIndex
from medsim.retrieval.ranking import keyword, rrf, validate_query


class RetrievalService:
    """Internal retrieval only; callers must enforce teaching mode before disclosure."""

    def __init__(self, load: Callable[[Scope], Release], index: QdrantIndex | None = None):
        self.load = load
        self.index = index

    def search(self, scope: Scope, query: str, mode: str, limit: int = 10) -> list[Hit]:
        validate_query(query, limit)
        before = self.load(scope)
        if before.scope != scope:
            raise RetrievalError("release loader returned wrong scope")
        if mode == "keyword":
            hits = keyword(before, query, limit)
        elif mode in {"dense", "sparse", "hybrid"} and self.index is not None:
            if mode == "hybrid":
                dense = self.index.search(before, query, max(30, limit), "dense")
                sparse = self.index.search(before, query, max(30, limit), "sparse")
                ranked = rrf([[u for u, _ in dense], [u for u, _ in sparse]], limit)
            else:
                ranked = self.index.search(before, query, limit, mode)
            units = {unit["unit_id"]: unit for unit in before.units}
            if any(unit not in units for unit, _ in ranked):
                raise RetrievalError("index returned unauthorized evidence")
            hits = [Hit(units[unit], score) for unit, score in ranked]
        else:
            raise RetrievalError("retrieval mode unavailable")
        after = self.load(scope)
        if (before.scope, before.digest, before.revision) != (after.scope, after.digest, after.revision):
            raise RetrievalError("release changed during retrieval")
        return hits
