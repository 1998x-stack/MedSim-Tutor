"""Test local ingestion, immutable versions and source provenance."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

import pytest

from medsim.knowledge.ingestion import IngestionError, SourceMetadata, ingest


@pytest.fixture
def metadata():
    return SourceMetadata(
        "demo", "1.0", None, "2026-12-12", "zh-CN",
        "pending_verification", "not_enabled", True,
    )


@pytest.fixture
def roots(tmp_path):
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    return incoming, tmp_path / "storage"


def test_idempotent_and_provenance(roots, metadata):
    incoming, store = roots
    raw = "# 标题\r\n\r\n| A | B |\r\n| - | - |\r\n| 1 | 2 |\r\n".encode()
    (incoming / "demo.md").write_bytes(raw)
    first = ingest(incoming, Path("demo.md"), store, metadata)
    second = ingest(incoming, Path("demo.md"), store, metadata)
    assert first == second
    assert first.review_status == "draft"
    assert first.sha256 == sha256(raw).hexdigest()
    assert (store / first.raw_path).read_bytes() == raw
    assert (first.spans[1].start_line, first.spans[1].end_line) == (3, 5)
    assert first.spans[1].content == "| A | B |\n| - | - |\n| 1 | 2 |"
    manifest = json.loads((store / "documents/demo/1.0.json").read_text())
    assert manifest["source"]["simulation_only"] is True
    assert manifest["spans"][1]["unit_id"] == first.spans[1].unit_id


def test_conflicting_version_preserves_original(roots, metadata):
    incoming, store = roots
    path = incoming / "demo.md"
    path.write_text("old", encoding="utf-8")
    first = ingest(incoming, Path(path.name), store, metadata)
    path.write_text("new", encoding="utf-8")
    with pytest.raises(IngestionError, match="immutable"):
        ingest(incoming, Path(path.name), store, metadata)
    assert (store / first.raw_path).read_text() == "old"
    second = ingest(incoming, Path(path.name), store, replace(metadata, version="2"))
    assert second.spans[0].unit_id != first.spans[0].unit_id


@pytest.mark.parametrize("name,raw", [
    ("empty.md", b" \n"),
    ("binary.md", b"a\x00b"),
    ("invalid.md", b"\xff"),
    ("unsupported.pdf", b"%PDF"),
    ("unsupported.html", b"<p>hello</p>"),
])
def test_invalid_documents(roots, metadata, name, raw):
    incoming, store = roots
    (incoming / name).write_bytes(raw)
    with pytest.raises(IngestionError):
        ingest(incoming, Path(name), store, metadata)
    assert not store.exists()


def test_size_limit(roots, metadata, monkeypatch):
    incoming, store = roots
    (incoming / "big.md").write_bytes(b"12345")
    monkeypatch.setattr("medsim.knowledge.ingestion.MAX_BYTES", 4)
    with pytest.raises(IngestionError, match="size"):
        ingest(incoming, Path("big.md"), store, metadata)


@pytest.mark.parametrize("changes", [
    {"source_id": "../escape"},
    {"version": ".."},
    {"acquired_at": "not-a-date"},
    {"simulation_only": False},
    {"canonical_url": "https://user:password@example.com/manual"},
    {"canonical_url": "https://example.com/?token=secret"},
    {"redistribution_status": "permitted"},
])
def test_invalid_metadata(metadata, changes):
    with pytest.raises(IngestionError):
        replace(metadata, **changes).validate()


def test_traversal_and_symlink_escape(roots, metadata):
    incoming, store = roots
    outside = incoming.parent / "outside.md"
    outside.write_text("secret")
    (incoming / "link.md").symlink_to(outside)
    for path in (Path("../outside.md"), outside, Path("link.md")):
        with pytest.raises(IngestionError):
            ingest(incoming, path, store, metadata)


def test_storage_symlink_escape(roots, metadata):
    incoming, store = roots
    (incoming / "demo.md").write_text("test")
    outside = store.parent / "external"
    outside.mkdir()
    store.mkdir()
    (store / "objects").symlink_to(outside, target_is_directory=True)
    with pytest.raises(IngestionError):
        ingest(incoming, Path("demo.md"), store, metadata)
    assert list(outside.iterdir()) == []


def test_demo_fixture(roots):
    _, store = roots
    root = Path(__file__).resolve().parents[1] / "data/demo"
    course = json.loads((root / "courses/device_orientation.json").read_text())
    source = SourceMetadata(
        course["source_id"], course["source_version"], None,
        "2026-12-12", "zh-CN", "verified", "not_enabled", True,
    )
    result = ingest(root, Path("knowledge/device_orientation.md"), store, source)
    assert course["simulation_only"] and result.source.simulation_only
    assert course["review_status"] == result.review_status == "draft"
    for rule in course["rules"]:
        assert any(rule["id"] in span.content for span in result.spans)
