"""Frozen migration 0003: synthetic release records, separate from draft content."""

import sqlalchemy as sa

from medsim.persistence.schema_v1 import courses

# Separate metadata prevents migration 0002 create_all from seeing future tables.
metadata = sa.MetaData()

releases = sa.Table(
    "course_releases", metadata,
    sa.Column("course_id", sa.String(80), primary_key=True),
    sa.Column("course_version", sa.String(80), primary_key=True),
    sa.Column("simulation_only", sa.Boolean, nullable=False, server_default=sa.true()),
    sa.Column("state", sa.String(20), nullable=False),
    sa.Column("snapshot_sha256", sa.String(64), nullable=False),
    sa.Column("snapshot", sa.JSON, nullable=False),
    sa.Column("submitted_by", sa.String(80), nullable=False),
    sa.Column("approved_by", sa.String(80)),
    sa.Column("revision", sa.Integer, nullable=False),
    sa.ForeignKeyConstraint(
        ["course_id", "course_version", "simulation_only"],
        [courses.c.course_id, courses.c.version, courses.c.simulation_only],
    ),
    sa.CheckConstraint("simulation_only = true", name="ck_release_synthetic_only"),
    sa.CheckConstraint(
        "state IN ('pending','approved','rejected','published','revoked','archived')",
        name="ck_release_state",
    ),
    sa.CheckConstraint("revision >= 1", name="ck_release_revision"),
    sa.CheckConstraint(
        "approved_by IS NULL OR approved_by <> submitted_by", name="ck_release_separation"
    ),
    sa.CheckConstraint(
        "state NOT IN ('approved','published','revoked','archived') OR approved_by IS NOT NULL",
        name="ck_release_approval",
    ),
)

events = sa.Table(
    "course_review_events", metadata,
    sa.Column("course_id", sa.String(80), primary_key=True),
    sa.Column("course_version", sa.String(80), primary_key=True),
    sa.Column("revision", sa.Integer, primary_key=True),
    sa.Column("actor_id", sa.String(80), nullable=False),
    sa.Column("action", sa.String(20), nullable=False),
    sa.Column("reason", sa.String(500), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.ForeignKeyConstraint(
        ["course_id", "course_version"], [releases.c.course_id, releases.c.course_version]
    ),
)
