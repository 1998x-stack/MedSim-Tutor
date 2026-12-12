"""Deterministic retrieval tests; embeddings here are fixtures, not BGE results."""

from dataclasses import replace
from hashlib import sha256

import pytest

from medsim.retrieval.models import Release, RetrievalError, Scope, Vector
from medsim.retrieval.ranking import keyword, rrf, tokens
from medsim.retrieval.service import RetrievalService


def release_fixture():
    scope = Scope("demo", "1")
    units = []
    for i, content in enumerate(["选择蓝色标记", "确认按钮", "错误颜色扣分"]):
        units.append({"unit_id": str(i), "content": content,
                      "content_sha256": sha256(content.encode()).hexdigest(),
                      "course_id": "demo", "course_version": "1", "simulation_only": True,
                      "publication_status": "published", "release_revision": 3,
                      "snapshot_sha256": "a" * 64, "locator": {"start_line": i + 1}})
    return Release.from_export(scope, units)


def test_keyword_chinese():
    release = release_fixture()
    assert "蓝色" in tokens("蓝色")
    assert keyword(release, "蓝色标记")[0].unit["unit_id"] == "0"
    assert keyword(release, "voltage") == []


def test_rrf_unique_and_deterministic():
    assert rrf([["a", "a", "b"], ["b", "c"]], 3) == rrf([["a", "b"], ["b", "c"]], 3)
    assert rrf([["a", "b"], ["b"]], 2)[0][0] == "b"


def test_release_rejects_wrong_scope():
    release = release_fixture()
    with pytest.raises(RetrievalError):
        Release.from_export(Scope("other", "1"), list(release.units))
    with pytest.raises(RetrievalError):
        Scope("demo", "1", False)


def test_revocation_during_search():
    release = release_fixture()
    values = iter([release, replace(release, revision=4)])
    service = RetrievalService(lambda _: next(values))
    with pytest.raises(RetrievalError, match="changed"):
        service.search(release.scope, "蓝色", "keyword")


def test_unavailable_vector_no_fallback():
    release = release_fixture()
    with pytest.raises(RetrievalError, match="unavailable"):
        RetrievalService(lambda _: release).search(release.scope, "蓝色", "hybrid")


@pytest.mark.parametrize("vector", [Vector((0.0, 0.0), {}), Vector((1.0,), {}),
                                    Vector((1.0, 0.0), {-1: 2.0}),
                                    Vector((1.0, 0.0), {1: float("nan")})])
def test_invalid_embeddings(vector):
    with pytest.raises(RetrievalError):
        vector.validate(2)
