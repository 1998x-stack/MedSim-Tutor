"""Local-only import CLI; no automated downloads or medical publication."""

import argparse
import json
from pathlib import Path

import sqlalchemy as sa

from medsim.config import Settings
from medsim.knowledge.ingestion import IngestionError, SourceMetadata, ingest
from medsim.persistence.repository import VersionConflict, persist_document


def main() -> int:
    """Import one document and print a non-content summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--storage-root", type=Path, required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--url")
    parser.add_argument("--acquired-at", required=True)
    parser.add_argument("--language", required=True)
    parser.add_argument("--simulation-only", action="store_true")
    parser.add_argument("--persist-db", action="store_true")
    args = parser.parse_args()
    metadata = SourceMetadata(
        source_id=args.source_id, version=args.version, canonical_url=args.url,
        acquired_at=args.acquired_at, language=args.language,
        license_status="pending_verification", redistribution_status="not_enabled",
        simulation_only=args.simulation_only,
    )
    persisted = None
    try:
        result = ingest(args.input_root, args.file, args.storage_root, metadata)
        if args.persist_db:
            engine = sa.create_engine(Settings().database_url)
            try:
                with engine.begin() as connection:
                    persisted = persist_document(connection, result)
            finally:
                engine.dispose()
    except (IngestionError, OSError, ValueError, VersionConflict, sa.exc.SQLAlchemyError):
        # 不向终端泄露原始文档、URL 凭据或异常路径。
        print(json.dumps({"status": "FAIL", "reason": "invalid or inaccessible source"}))
        return 1
    print(json.dumps({
        "status": "PASS", "source_id": metadata.source_id, "version": metadata.version,
        "new_database_document": persisted, "sha256": result.sha256, "span_count": len(result.spans),
        "review_status": result.review_status, "simulation_only": metadata.simulation_only,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
