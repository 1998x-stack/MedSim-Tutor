"""Trusted local synthetic retrieval and index smoke; no learner-facing endpoint."""

import argparse
import json
from pathlib import Path

import httpx
import sqlalchemy as sa

from medsim.config import Settings
from medsim.knowledge.publication import ReviewError, export_published
from medsim.retrieval.embedding import BgeM3
from medsim.retrieval.models import Release, RetrievalError, Scope
from medsim.retrieval.qdrant import QdrantIndex
from medsim.retrieval.service import RetrievalService


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "search"])
    parser.add_argument("--course", default="demo-device-orientation")
    parser.add_argument("--version", default="1.0")
    parser.add_argument("--query", default="任务 A 选择什么颜色")
    parser.add_argument("--mode", choices=["keyword", "dense", "sparse", "hybrid"], default="keyword")
    parser.add_argument("--model-path", type=Path)
    parser.add_argument("--fingerprint")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--qdrant-url", default="http://127.0.0.1:6333")
    args = parser.parse_args()
    engine = sa.create_engine(Settings().database_url)

    def load(scope: Scope) -> Release:
        # 每次读取开启独立事务，不复用旧数据库快照。
        with engine.connect() as connection:
            return Release.from_export(scope, export_published(
                connection, course_id=scope.course_id, version=scope.version, simulation_only=True,
            ))

    try:
        scope = Scope(args.course, args.version)
        with httpx.Client(base_url=args.qdrant_url, timeout=30, trust_env=False) as client:
            index = None
            if args.command == "build" or args.mode != "keyword":
                if not args.model_path or not args.fingerprint:
                    raise RetrievalError("model path and fingerprint required")
                index = QdrantIndex(client, BgeM3(args.model_path, args.fingerprint, args.device))
            if args.command == "build":
                release = load(scope)
                index.build(release)
                if (latest := load(scope)).digest != release.digest or latest.revision != release.revision:
                    raise RetrievalError("release changed during build")
                print(json.dumps({"status": "PASS", "collection": index.collection(release)}))
            else:
                hits = RetrievalService(load, index).search(scope, args.query, args.mode)
                print(json.dumps({
                    "status": "PASS", "mode": args.mode,
                    "hits": [{"unit_id": hit.unit["unit_id"], "score": hit.score,
                              "locator": hit.unit["locator"]} for hit in hits],
                }, ensure_ascii=False))
    except (RetrievalError, ReviewError, sa.exc.SQLAlchemyError, OSError, RuntimeError):
        print(json.dumps({"status": "FAIL", "reason": "retrieval unavailable"}))
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
