"""Import the original synthetic demo into the migrated PostgreSQL database."""

import argparse
import json
from pathlib import Path

import sqlalchemy as sa
from pydantic import ValidationError

from medsim.config import Settings
from medsim.curriculum.models import DemoCourse
from medsim.knowledge.ingestion import IngestionError, SourceMetadata, ingest
from medsim.persistence.repository import VersionConflict, persist_demo_course, persist_document


def main() -> int:
    """Import only the bundled nonclinical fixture; never publish knowledge."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo-root", type=Path, default=Path("data/demo"))
    parser.add_argument("--storage-root", type=Path, default=Path("data/runtime/ingestion"))
    args = parser.parse_args()
    engine = sa.create_engine(Settings().database_url)
    try:
        course = DemoCourse.model_validate_json(
            (args.demo_root / "courses/device_orientation.json").read_text(encoding="utf-8")
        )
        source = SourceMetadata(
            course.source_id, course.source_version, None, "2026-12-12", "zh-CN",
            "pending_verification", "not_enabled", True,
        )
        document = ingest(
            args.demo_root, Path("knowledge/device_orientation.md"), args.storage_root, source
        )
        with engine.begin() as connection:
            new_document = persist_document(connection, document)
            new_course = persist_demo_course(connection, course)
    except (OSError, IngestionError, ValidationError, VersionConflict, sa.exc.SQLAlchemyError):
        print(json.dumps({"status": "FAIL", "reason": "draft import failed"}))
        return 1
    finally:
        engine.dispose()
    print(json.dumps({
        "status": "PASS", "simulation_only": True, "review_status": "draft",
        "new_document": new_document, "new_course": new_course,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
