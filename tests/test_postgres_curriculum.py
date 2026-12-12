"""Real PostgreSQL integration tests on an explicitly opted-in test database."""

import os
from dataclasses import replace
from pathlib import Path

import pytest
import sqlalchemy as sa

from medsim.config import Settings
from medsim.curriculum.models import DemoCourse
from medsim.knowledge.ingestion import SourceMetadata, ingest
from medsim.persistence import schema_v1 as schema
from medsim.persistence.repository import VersionConflict, persist_demo_course, persist_document

pytestmark = pytest.mark.skipif(
    os.environ.get("MEDSIM_TEST_POSTGRES") != "1",
    reason="requires migrated disposable PostgreSQL test database",
)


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


def test_roundtrip_and_idempotence(connection, imported):
    document, course = imported
    assert persist_document(connection, document)
    assert persist_demo_course(connection, course)
    assert connection.execute(sa.select(sa.func.count()).select_from(schema.course_documents)).scalar() == 1
    assert connection.execute(sa.select(sa.func.count()).select_from(schema.steps)).scalar() == 2
    assert not persist_document(connection, document)
    assert not persist_demo_course(connection, course)
    assert connection.execute(sa.select(sa.func.count()).select_from(schema.units)).scalar() == len(
        document.spans
    )
    assert connection.execute(sa.select(sa.func.count()).select_from(schema.rules)).scalar() == 2
    assert connection.execute(sa.select(schema.documents.c.status)).scalar_one() == "draft"


def test_immutable_document_version(connection, imported):
    document, _ = imported
    persist_document(connection, document)
    with pytest.raises(VersionConflict):
        persist_document(connection, replace(document, original_filename="different.md"))


def test_cross_scope_link_rejected(connection, imported):
    document, course = imported
    clinical = replace(document, source=replace(
        document.source, simulation_only=False, canonical_url="https://example.org/doc"
    ))
    persist_document(connection, clinical)
    with pytest.raises(sa.exc.IntegrityError), connection.begin_nested():
        persist_demo_course(connection, course)
    assert connection.execute(sa.select(sa.func.count()).select_from(schema.courses)).scalar() == 0


def test_publication_forbidden(connection, imported):
    document, _ = imported
    persist_document(connection, document)
    with pytest.raises(sa.exc.IntegrityError), connection.begin_nested():
        connection.execute(schema.documents.update().values(status="published"))
