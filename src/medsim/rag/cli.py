"""Local synthetic RAG playground and reproducible engineering benchmark."""

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import httpx
import sqlalchemy as sa

from medsim.config import Settings
from medsim.evaluation.dataset import GoldenDataset, resolve_evidence
from medsim.knowledge.ingestion import SourceMetadata, ingest
from medsim.knowledge.publication import ReviewError, export_published
from medsim.providers import HTTPModelProvider
from medsim.rag.model import LLMSelector
from medsim.rag.reranker import BgeReranker
from medsim.rag.service import AnswerService
from medsim.retrieval.embedding import BgeM3
from medsim.retrieval.models import Release, RetrievalError, Scope
from medsim.retrieval.qdrant import QdrantIndex
from medsim.retrieval.service import RetrievalService


async def benchmark(service: AnswerService, scope: Scope, mode: str, backend: str) -> dict:
    """Evaluate all cases without supplying their expected IDs to the answer engine."""
    root = Path("data")
    dataset = GoldenDataset.model_validate_json(
        (root / "evaluation/synthetic_golden_v1.json").read_text(encoding="utf-8")
    )
    if scope != Scope(dataset.course_id, dataset.course_version):
        raise RetrievalError("benchmark scope mismatch")
    with TemporaryDirectory() as temporary:
        document = ingest(
            root / "demo", Path("knowledge/device_orientation.md"), Path(temporary),
            SourceMetadata(dataset.source_id, dataset.source_version, None,
                           "2026-12-12", "zh-CN", "pending_verification", "not_enabled", True),
        )
        expected = resolve_evidence(dataset, document)
    initial = service.retrieval.load(scope)
    if {unit["unit_id"] for unit in initial.units} != {span.unit_id for span in document.spans}:
        raise RetrievalError("benchmark source mismatch")
    rows = []
    for case in dataset.cases:
        start = perf_counter()
        answer = await service.answer(scope, case.question, case.mode, mode)
        ids = [citation.unit_id for citation in answer.citations]
        rows.append({
            "case_id": case.case_id, "split": case.split,
            "expected_behavior": case.expected_behavior, "actual_behavior": answer.status,
            "expected_ids": expected[case.case_id], "actual_ids": ids,
            "correct": answer.status == case.expected_behavior
            and set(ids) == set(expected[case.case_id]),
            "elapsed_ms": round((perf_counter() - start) * 1000, 3),
            "response": asdict(answer),
        })
    latest = service.retrieval.load(scope)
    if (latest.revision, latest.digest) != (initial.revision, initial.digest):
        raise RetrievalError("benchmark release changed")
    summary = {}
    for split in ("all", "development", "holdout"):
        selected = [row for row in rows if split == "all" or row["split"] == split]
        supported = [row for row in selected if row["expected_ids"]]
        denied = [row for row in selected if not row["expected_ids"]]
        summary[split] = {
            "cases": len(selected), "correct": sum(row["correct"] for row in selected),
            "supported_cases": len(supported),
            "supported_correct": sum(row["correct"] for row in supported),
            "policy_cases": len(denied),
            "policy_correct": sum(row["correct"] for row in denied),
            "policy_evidence_leaks": sum(bool(row["actual_ids"]) for row in denied),
            "runtime_errors": sum(row["actual_behavior"] in {
                "refuse_unavailable", "refuse_invalid_output",
            } for row in selected),
        }
    return {"dataset_id": dataset.dataset_id, "dataset_version": dataset.version,
            "source_sha256": dataset.source_sha256, "release_sha256": initial.digest,
            "backend": backend, "retrieval_mode": mode, "simulation_only": True,
            "summary": summary, "rows": rows}


async def run(args: argparse.Namespace) -> int:
    settings = Settings()
    engine = sa.create_engine(settings.database_url)

    def load(scope: Scope) -> Release:
        with engine.connect() as connection:
            return Release.from_export(scope, export_published(
                connection, course_id=scope.course_id, version=scope.version, simulation_only=True,
            ))

    try:
        scope = Scope("demo-device-orientation", "1.0")
        async with httpx.AsyncClient(trust_env=False) as llm_client:
            with httpx.Client(base_url=args.qdrant_url, timeout=30, trust_env=False) as vector_client:
                index = None
                if args.mode not in {"keyword", "parent_keyword"}:
                    if not args.model_path or not args.fingerprint:
                        raise RetrievalError("embedding model path and fingerprint required")
                    index = QdrantIndex(vector_client, BgeM3(
                        args.model_path, args.fingerprint, args.device,
                    ))
                model = None
                if args.reranker_path:
                    if not args.reranker_fingerprint:
                        raise RetrievalError("reranker fingerprint required")
                    model = BgeReranker(args.reranker_path, args.reranker_fingerprint, args.device)
                selector = (LLMSelector(HTTPModelProvider(settings, llm_client))
                            if args.backend == "llm" else None)
                service = AnswerService(RetrievalService(load, index), selector, model)
                if args.command == "ask":
                    answer = await service.answer(scope, args.question, args.teaching_mode, args.mode)
                    print(json.dumps(asdict(answer), ensure_ascii=False))
                    return 1 if answer.status in {"refuse_unavailable", "refuse_invalid_output"} else 0
                report = await benchmark(service, scope, args.mode, args.backend)
                report["model"] = settings.llm_model if selector else None
                report["embedding_fingerprint"] = args.fingerprint if index else None
                report["reranker_fingerprint"] = args.reranker_fingerprint if model else None
                suffix = "_rerank" if model else ""
                output = Path(
                    f"data/runtime/rag_{args.backend}_{args.mode}{suffix}_report.json"
                )
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
                print(json.dumps({"status": "COMPLETE", "backend": args.backend, "mode": args.mode,
                                  "summary": report["summary"]}))
                # Runtime failures must not be reported as a successful model benchmark.
                summary = report["summary"]["all"]
                return int(bool(summary["policy_evidence_leaks"] or summary["runtime_errors"]))
    except (RetrievalError, ReviewError, sa.exc.SQLAlchemyError, OSError, RuntimeError, ValueError):
        print(json.dumps({"status": "FAIL", "reason": "RAG runtime unavailable"}))
        return 1
    finally:
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["ask", "benchmark"])
    parser.add_argument("--backend", choices=["extractive", "llm"], default="extractive")
    parser.add_argument("--mode", choices=["keyword", "parent_keyword", "dense", "sparse", "hybrid"],
                        default="keyword")
    parser.add_argument("--question", default="任务 A 要选择什么颜色？")
    parser.add_argument("--teaching-mode", choices=["practice", "assessment", "review"],
                        default="practice")
    parser.add_argument("--model-path", type=Path)
    parser.add_argument("--fingerprint")
    parser.add_argument("--reranker-path", type=Path)
    parser.add_argument("--reranker-fingerprint")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--qdrant-url", default="http://127.0.0.1:6333")
    return asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
