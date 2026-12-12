"""Integration tests reuse the disposable PostgreSQL fixture from P1-C."""

import os

import pytest
import sqlalchemy as sa

from medsim.knowledge.publication import LocalAuthority, ReviewError, export_published, transition
from medsim.persistence import schema_v1 as schema
from medsim.persistence.repository import persist_demo_course, persist_document
from medsim.persistence.schema_review_v1 import events, releases

pytestmark = pytest.mark.skipif(
    os.environ.get("MEDSIM_TEST_POSTGRES") != "1",
    reason="requires migrated disposable PostgreSQL test database",
)

AUTH = LocalAuthority({"author": "author", "reviewer": "reviewer", "publisher": "publisher"})


def move(conn, course, actor, action, revision, authority=AUTH):
    return transition(
        conn, authority, course_id=course.course_id, version=course.version,
        actor=actor, action=action, reason="synthetic engineering review",
        expected_revision=revision,
    )


def read(conn, course, scope=True):
    return export_published(
        conn, course_id=course.course_id, version=course.version, simulation_only=scope,
    )


def seed(conn, imported):
    document, course = imported
    persist_document(conn, document)
    persist_demo_course(conn, course)
    return document, course


def test_release_lifecycle(connection, imported):
    document, course = seed(connection, imported)
    assert read(connection, course) == []
    assert move(connection, course, "author", "submit", 0) == 1
    assert read(connection, course) == []
    assert move(connection, course, "reviewer", "approve", 1) == 2
    assert read(connection, course) == []
    assert move(connection, course, "publisher", "publish", 2) == 3
    exported = read(connection, course)
    assert {unit["unit_id"] for unit in exported} == {span.unit_id for span in document.spans}
    assert all(unit["simulation_only"] for unit in exported)
    assert read(connection, course, False) == []
    assert export_published(connection, course_id=course.course_id, version="other",
                            simulation_only=True) == []
    assert move(connection, course, "publisher", "revoke", 3) == 4
    assert read(connection, course) == []
    assert connection.execute(sa.select(events.c.action).order_by(events.c.revision)).scalars().all() == [
        "submit", "approve", "publish", "revoke",
    ]


def test_authority_and_stale_revision(connection, imported):
    _, course = seed(connection, imported)
    with pytest.raises(ReviewError, match="role"):
        move(connection, course, "unknown", "submit", 0)
    move(connection, course, "author", "submit", 0)
    with pytest.raises(ReviewError, match="stale"):
        move(connection, course, "reviewer", "approve", 0)
    with pytest.raises(ReviewError, match="self review"):
        move(connection, course, "author", "approve", 1, LocalAuthority({"author": "reviewer"}))
    with pytest.raises(ReviewError, match="transition"):
        move(connection, course, "publisher", "publish", 1)
    assert read(connection, course) == []
    assert connection.execute(sa.select(sa.func.count()).select_from(events)).scalar() == 1


def test_snapshot_changes_cannot_publish(connection, imported):
    _, course = seed(connection, imported)
    move(connection, course, "author", "submit", 0)
    move(connection, course, "reviewer", "approve", 1)
    connection.execute(schema.steps.update().values(event="tampered"))
    with pytest.raises(ReviewError, match="snapshot changed"):
        move(connection, course, "publisher", "publish", 2)
    assert read(connection, course) == []


def test_reject_is_terminal(connection, imported):
    _, course = seed(connection, imported)
    move(connection, course, "author", "submit", 0)
    move(connection, course, "reviewer", "reject", 1)
    with pytest.raises(ReviewError, match="transition"):
        move(connection, course, "author", "submit", 2)
    assert read(connection, course) == []


def test_clinical_release_hard_block(connection):
    connection.execute(schema.courses.insert().values(
        course_id="medical-draft", version="1", title="unreviewed medical draft",
        simulation_only=False, status="draft", fixture_sha256="0" * 64,
    ))
    with pytest.raises(ReviewError, match="synthetic"):
        transition(connection, AUTH, course_id="medical-draft", version="1", actor="author",
                   action="submit", reason="not permitted", expected_revision=0)
    with pytest.raises(sa.exc.IntegrityError), connection.begin_nested():
        connection.execute(releases.insert().values(
            course_id="medical-draft", course_version="1", simulation_only=False,
            state="pending", snapshot_sha256="0" * 64, snapshot={},
            submitted_by="author", revision=1,
        ))
