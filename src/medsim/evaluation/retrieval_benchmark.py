"""Evaluate retrieval only on supported synthetic questions; no answer-quality claims."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import sqlalchemy as sa

from medsim.config import Settings
from medsim.evaluation.dataset import GoldenDataset, resolve_evidence
from medsim.knowledge.ingestion import SourceMetadata, ingest
from medsim.knowledge.publication import export_published
from medsim.retrieval.models import Release, Scope
from medsim.retrieval.service import RetrievalService


def evaluate(dataset: GoldenDataset, expected: dict[str, list[str]],
             service: RetrievalService, scope: Scope) -> dict:
    """Compute recall and MRR over exact evidence IDs, separated by split."""
    rows = []
    for case in dataset.cases:
        relevant = set(expected[case.case_id])
        if not relevant:
            continue
        start = perf_counter()
        hits = service.search(scope, case.question, "keyword", 10)
        elapsed_ms = (perf_counter() - start) * 1000
        ids = [hit.unit["unit_id"] for hit in hits]
        first = next((i for i, unit in enumerate(ids, 1) if unit in relevant), None)
        rows.append({
            "case_id": case.case_id, "split": case.split, "expected_ids": sorted(relevant),
            "retrieved_ids": ids, "recall_at_10": len(relevant.intersection(ids)) / len(relevant),
            "recall_at_1": int(bool(ids) and ids[0] in relevant),
            "reciprocal_rank": 1 / first if first else 0.0,
            "elapsed_ms": round(elapsed_ms, 3),
        })
    summary = {}
    for split in ("all", "development", "holdout"):
        selected = [row for row in rows if split == "all" or row["split"] == split]
        if selected:
            summary[split] = {"cases": len(selected), **{
                field: round(sum(row[field] for row in selected) / len(selected), 4)
                for field in ("recall_at_10", "recall_at_1", "reciprocal_rank")
            }}
    return {"dataset_id": dataset.dataset_id, "version": dataset.version,
            "source_sha256": dataset.source_sha256, "mode": "keyword",
            "simulation_only": True, "excluded_policy_cases": len(dataset.cases) - len(rows),
            "summary": summary, "rows": rows}


def main() -> int:
    root = Path("data")
    dataset = GoldenDataset.model_validate_json(
        (root / "evaluation/synthetic_golden_v1.json").read_text(encoding="utf-8")
    )
    scope = Scope(dataset.course_id, dataset.course_version)
    engine = sa.create_engine(Settings().database_url)

    def load(value: Scope) -> Release:
        with engine.connect() as connection:
            return Release.from_export(value, export_published(
                connection, course_id=value.course_id, version=value.version, simulation_only=True,
            ))

    try:
        with TemporaryDirectory() as temporary:
            document = ingest(
                root / "demo", Path("knowledge/device_orientation.md"), Path(temporary),
                SourceMetadata(dataset.source_id, dataset.source_version, None,
                               "2026-12-12", "zh-CN", "pending_verification", "not_enabled", True),
            )
            expected = resolve_evidence(dataset, document)
            release = load(scope)
            if {unit["unit_id"] for unit in release.units} != {span.unit_id for span in document.spans}:
                raise ValueError("published corpus differs from frozen benchmark source")
            result = evaluate(dataset, expected, RetrievalService(load), scope)
            output = root / "runtime/retrieval_keyword_report.json"
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps({"status": "PASS", "summary": result["summary"],
                              "excluded_policy_cases": result["excluded_policy_cases"]}))
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
