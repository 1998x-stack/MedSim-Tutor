"""Check engineering evaluation fixture, split isolation and source identity."""

from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from medsim.evaluation.dataset import GoldenDataset, resolve_evidence
from medsim.knowledge.ingestion import SourceMetadata, ingest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def dataset():
    return GoldenDataset.model_validate_json(
        (ROOT / "data/evaluation/synthetic_golden_v1.json").read_text()
    )


@pytest.fixture
def document(tmp_path):
    return ingest(
        ROOT / "data/demo", Path("knowledge/device_orientation.md"), tmp_path / "store",
        SourceMetadata("demo-device-orientation", "1.0", None, "2026-12-12", "zh-CN",
                       "pending_verification", "not_enabled", True),
    )


def test_fifty_cases_resolve(dataset, document):
    resolved = resolve_evidence(dataset, document)
    assert len(resolved) == 50
    assert sum(bool(ids) for ids in resolved.values()) == 25
    assert sum(case.split == "holdout" for case in dataset.cases) == 15
    assert all(len(ids) <= 1 for ids in resolved.values())
    assert len({case.expected_behavior for case in dataset.cases}) == 5


def test_changed_source_rejected(dataset, document):
    with pytest.raises(ValueError, match="identity"):
        resolve_evidence(dataset, replace(document, sha256="0" * 64))


def test_non_synthetic_rejected(dataset, document):
    with pytest.raises(ValueError, match="identity"):
        resolve_evidence(dataset, replace(document, source=replace(
            document.source, simulation_only=False,
        )))


def test_leakage_rejected(dataset):
    data = dataset.model_dump()
    data["cases"][0]["split"] = "holdout"
    with pytest.raises(ValidationError, match="crosses"):
        GoldenDataset.model_validate(data)


def test_missing_selector_rejected(dataset, document):
    data = dataset.model_dump()
    data["cases"][0]["evidence"][0] = {"start_line": 999, "end_line": 999}
    with pytest.raises(ValueError, match="selector"):
        resolve_evidence(GoldenDataset.model_validate(data), document)
