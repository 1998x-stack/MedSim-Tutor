"""Trusted local synthetic review workflow; no external identity or medical publication.

An operator supplies an administrator-controlled actor-to-role mapping. This
is not HTTP authentication or a qualified clinician credential registry.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import sqlalchemy as sa
from sqlalchemy.engine import Connection

from medsim.knowledge.ingestion import IDENTIFIER
from medsim.persistence import schema_v1 as schema
from medsim.persistence.repository import _digest
from medsim.persistence.schema_review_v1 import events, releases

Role = Literal["author", "reviewer", "publisher"]


class ReviewError(ValueError):
    """Invalid transition, authority, scope or stale snapshot."""


@dataclass(frozen=True)
class LocalAuthority:
    """Trusted in-process role configuration; never take this from request JSON."""

    roles: Mapping[str, Role]

    def require(self, actor: str, role: Role) -> None:
        """Require an explicitly assigned role."""
        if not IDENTIFIER.fullmatch(actor) or self.roles.get(actor) != role:
            raise ReviewError("actor lacks required role")


def _course_key(table: sa.Table, course_id: str, version: str):
    return sa.and_(table.c.course_id == course_id, table.c.course_version == version)


def _snapshot(connection: Connection, course_id: str, version: str) -> dict:
    """Freeze course content, rules and exact linked source units in canonical order."""
    course = connection.execute(sa.select(schema.courses).where(
        schema.courses.c.course_id == course_id, schema.courses.c.version == version,
    ).with_for_update()).mappings().one_or_none()
    if not course or not course["simulation_only"]:
        raise ReviewError("only synthetic draft courses can be released")
    linked = schema.course_documents.join(schema.documents, sa.and_(
        schema.course_documents.c.source_id == schema.documents.c.source_id,
        schema.course_documents.c.source_version == schema.documents.c.version,
    ))
    docs = connection.execute(sa.select(schema.documents).select_from(linked).where(
        _course_key(schema.course_documents, course_id, version),
    ).order_by(schema.documents.c.source_id, schema.documents.c.version)).mappings().all()
    if not docs or any(not doc["simulation_only"] for doc in docs):
        raise ReviewError("missing or invalid synthetic sources")
    knowledge = []
    for doc in docs:
        rows = connection.execute(sa.select(schema.units).where(
            schema.units.c.source_id == doc["source_id"],
            schema.units.c.source_version == doc["version"],
        ).order_by(schema.units.c.ordinal)).mappings().all()
        if not rows:
            raise ReviewError("source has no knowledge units")
        knowledge.extend(dict(row) for row in rows)
    curriculum = {}
    for table in (schema.scenarios, schema.steps, schema.prerequisites, schema.errors, schema.rules):
        rows = connection.execute(sa.select(table).where(
            _course_key(table, course_id, version),
        ).order_by(*table.primary_key.columns)).mappings().all()
        curriculum[table.name] = [dict(row) for row in rows]
    if not curriculum["scenarios"] or not curriculum["procedure_steps"]:
        raise ReviewError("course lacks required teaching structure")
    return {
        "course": dict(course), "documents": [dict(doc) for doc in docs],
        "units": knowledge, "curriculum": curriculum,
    }


def transition(
    connection: Connection, authority: LocalAuthority, *, course_id: str, version: str,
    actor: str, action: str, reason: str, expected_revision: int,
) -> int:
    """Apply one authorized transition and append an audit record in caller transaction.

    Lock the course row to serialize first submission and future transitions.
    Every new revision requires an expected revision to prevent stale operations.
    Rejected/archived/revoked versions are terminal; edit by creating a new version.
    """
    policy = {
        "submit": ("author", None, "pending"),
        "approve": ("reviewer", "pending", "approved"),
        "reject": ("reviewer", "pending", "rejected"),
        "publish": ("publisher", "approved", "published"),
        "revoke": ("publisher", "published", "revoked"),
        "archive": ("publisher", "published", "archived"),
    }
    if action not in policy or not reason.strip() or len(reason) > 500:
        raise ReviewError("invalid action or reason")
    role, before, after = policy[action]
    authority.require(actor, role)
    snapshot = _snapshot(connection, course_id, version)
    key = _course_key(releases, course_id, version)
    existing = connection.execute(sa.select(releases).where(key).with_for_update()).mappings().one_or_none()
    revision = existing["revision"] if existing else 0
    if revision != expected_revision or (existing["state"] if existing else None) != before:
        raise ReviewError("stale revision or invalid transition")
    digest = _digest(snapshot)
    if existing is None:
        connection.execute(releases.insert().values(
            course_id=course_id, course_version=version, simulation_only=True,
            state=after, snapshot=snapshot, snapshot_sha256=digest,
            submitted_by=actor, revision=1,
        ))
    else:
        if action in {"approve", "reject", "publish"} and digest != existing["snapshot_sha256"]:
            raise ReviewError("review snapshot changed; create a new version")
        if action in {"approve", "reject"} and actor == existing["submitted_by"]:
            raise ReviewError("self review is forbidden")
        if action == "publish" and actor in {existing["submitted_by"], existing["approved_by"]}:
            raise ReviewError("publisher must be independent")
        values = {"state": after, "revision": revision + 1}
        if action == "approve":
            values["approved_by"] = actor
        connection.execute(releases.update().where(key).values(**values))
    connection.execute(events.insert().values(
        course_id=course_id, course_version=version, revision=revision + 1,
        actor_id=actor, action=action, reason=reason.strip(),
    ))
    return revision + 1


def export_published(
    connection: Connection, *, course_id: str, version: str, simulation_only: bool,
) -> list[dict]:
    """Export only a frozen, still-published synthetic release for an exact course version."""
    if simulation_only is not True:
        return []
    row = connection.execute(sa.select(releases).where(
        _course_key(releases, course_id, version),
        releases.c.state == "published", releases.c.simulation_only.is_(True),
    )).mappings().one_or_none()
    if row is None:
        return []
    snapshot = row["snapshot"]
    if _digest(snapshot) != row["snapshot_sha256"]:
        raise ReviewError("release snapshot integrity failure")
    return [{
        **unit, "course_id": course_id, "course_version": version,
        "publication_status": "published", "simulation_only": True,
        "release_revision": row["revision"], "snapshot_sha256": row["snapshot_sha256"],
    } for unit in snapshot["units"]]
