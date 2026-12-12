"""Shared disposable PostgreSQL fixtures for integration tests."""

from pathlib import Path

import pytest
import sqlalchemy as sa

from medsim.config import Settings
from medsim.curriculum.models import DemoCourse
from medsim.knowledge.ingestion import SourceMetadata, ingest


@pytest.fixture
def connection():
    settings = Settings()
    assert settings.app_env == "test", "integration tests require APP_ENV=test"
    engine = sa.create_engine(settings.database_url)
    try:
        with engine.connect() as conn:
            tx = conn.begin()
            try:
                yield conn
            finally:
                tx.rollback()
    finally:
        engine.dispose()


@pytest.fixture
def imported(tmp_path):
    root = Path(__file__).resolve().parents[1] / "data/demo"
    course = DemoCourse.model_validate_json(
        (root / "courses/device_orientation.json").read_text()
    )
    doc = ingest(
        root, Path("knowledge/device_orientation.md"), tmp_path / "store",
        SourceMetadata(course.source_id, course.source_version, None, "2026-12-12",
                       "zh-CN", "pending_verification", "not_enabled", True),
    )
    return doc, course


