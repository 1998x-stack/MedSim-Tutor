"""Transactional draft persistence with immutable version identities."""

import json
from dataclasses import asdict
from hashlib import sha256

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection

from medsim.curriculum.models import DemoCourse
from medsim.knowledge.ingestion import ImportedDocument, LocatedSpan
from medsim.persistence import schema_v1 as schema


class VersionConflict(ValueError):
    """An immutable identity is already occupied by different content."""


def _digest(value: object) -> str:
    """Hash canonical JSON independent of dictionary order."""
    return sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()).hexdigest()


def _insert_version(
    connection: Connection, table: sa.Table, row: dict, hash_field: str
) -> bool:
    """Insert one version; identical retries are no-ops, conflicts fail.

    Caller owns the transaction and must roll it back on any exception.
    """
    columns = list(table.primary_key.columns)
    # PostgreSQL RETURNING distinguishes an inserted row from a conflict.
    # Do not rely on driver rowcount for INSERT ... ON CONFLICT.
    inserted = connection.execute(
        insert(table).values(**row).on_conflict_do_nothing(
            index_elements=columns
        ).returning(*columns)
    ).first()
    if inserted is not None:
        return True
    predicate = sa.and_(*(column == row[column.name] for column in columns))
    existing = connection.execute(sa.select(table.c[hash_field]).where(predicate)).scalar_one()
    if existing != row[hash_field]:
        raise VersionConflict("immutable relational version conflict")
    return False


def persist_document(connection: Connection, document: ImportedDocument) -> bool:
    """Persist a validated importer result and its provenance in one transaction."""
    if document.review_status != "draft":
        raise ValueError("only draft documents may be persisted")
    document.source.validate()
    source = document.source
    row = {
        "source_id": source.source_id, "version": source.version,
        "simulation_only": source.simulation_only, "raw_sha256": document.sha256,
        "manifest_sha256": _digest(asdict(document)), "raw_path": document.raw_path,
        "media_type": document.media_type, "parser_version": document.parser_version,
        "source_metadata": asdict(source), "status": "draft",
    }
    if not _insert_version(connection, schema.documents, row, "manifest_sha256"):
        return False
    for ordinal, span in enumerate(document.spans, 1):
        locator = (
            {"locator": span.locator, "kind": span.kind, "cells": list(span.cells)}
            if isinstance(span, LocatedSpan)
            else {"start_line": span.start_line, "end_line": span.end_line}
        )
        connection.execute(schema.units.insert().values(
            unit_id=span.unit_id, source_id=source.source_id,
            source_version=source.version, ordinal=ordinal, content=span.content,
            content_sha256=span.content_sha256, locator=locator,
        ))
    return True


def persist_demo_course(connection: Connection, course: DemoCourse) -> bool:
    """Persist a synthetic course linked to its exact draft document version."""
    key = {"course_id": course.course_id, "course_version": course.version}
    scope = {**key, "scenario_id": "default"}
    row = {
        "course_id": course.course_id, "version": course.version,
        "title": course.title, "simulation_only": True, "status": "draft",
        "fixture_sha256": _digest(course.model_dump(mode="json")),
    }
    if not _insert_version(connection, schema.courses, row, "fixture_sha256"):
        return False
    connection.execute(schema.course_documents.insert().values(
        **key, source_id=course.source_id, source_version=course.source_version,
        simulation_only=True,
    ))
    connection.execute(schema.scenarios.insert().values(
        **scope, policy=course.policy.model_dump(mode="json"),
    ))
    for ordinal, step in enumerate(course.steps, 1):
        connection.execute(schema.steps.insert().values(
            **scope, step_id=step.id, ordinal=ordinal, event=step.event,
        ))
        for required in step.requires:
            connection.execute(schema.prerequisites.insert().values(
                **scope, step_id=step.id, required_step_id=required,
            ))
    for error in sorted({rule.error for rule in course.rules}):
        connection.execute(schema.errors.insert().values(**scope, error_code=error))
    for rule in course.rules:
        connection.execute(schema.rules.insert().values(
            **scope, rule_id=rule.id, error_code=rule.error, score_delta=rule.score_delta,
        ))
    return True
