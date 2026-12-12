"""Frozen P1 relational schema used by migration 0002.

Do not modify historical table definitions; later migrations must evolve
this schema explicitly. All content is draft until publication is implemented.
"""

import sqlalchemy as sa

metadata = sa.MetaData()
ID = sa.String(80)
HASH = sa.String(64)

documents = sa.Table(
    "document_versions", metadata,
    sa.Column("source_id", ID, primary_key=True),
    sa.Column("version", ID, primary_key=True),
    sa.Column("simulation_only", sa.Boolean, nullable=False),
    sa.Column("raw_sha256", HASH, nullable=False),
    sa.Column("manifest_sha256", HASH, nullable=False),
    sa.Column("raw_path", sa.Text, nullable=False),
    sa.Column("media_type", sa.String(150), nullable=False),
    sa.Column("parser_version", ID, nullable=False),
    sa.Column("source_metadata", sa.JSON, nullable=False),
    sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
    sa.CheckConstraint("status = 'draft'", name="ck_document_draft_only"),
    sa.UniqueConstraint("source_id", "version", "simulation_only", name="uq_doc_scope"),
)

units = sa.Table(
    "knowledge_units", metadata,
    sa.Column("unit_id", HASH, primary_key=True),
    sa.Column("source_id", ID, nullable=False),
    sa.Column("source_version", ID, nullable=False),
    sa.Column("ordinal", sa.Integer, nullable=False),
    sa.Column("content", sa.Text, nullable=False),
    sa.Column("content_sha256", HASH, nullable=False),
    sa.Column("locator", sa.JSON, nullable=False),
    sa.ForeignKeyConstraint(
        ["source_id", "source_version"], ["document_versions.source_id", "document_versions.version"]
    ),
    sa.UniqueConstraint("source_id", "source_version", "ordinal", name="uq_unit_order"),
    sa.CheckConstraint("ordinal >= 1", name="ck_unit_ordinal"),
)

courses = sa.Table(
    "course_versions", metadata,
    sa.Column("course_id", ID, primary_key=True),
    sa.Column("version", ID, primary_key=True),
    sa.Column("title", sa.Text, nullable=False),
    sa.Column("simulation_only", sa.Boolean, nullable=False),
    sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
    sa.Column("fixture_sha256", HASH, nullable=False),
    sa.CheckConstraint("status = 'draft'", name="ck_course_draft_only"),
    sa.UniqueConstraint("course_id", "version", "simulation_only", name="uq_course_scope"),
)

course_documents = sa.Table(
    "course_documents", metadata,
    sa.Column("course_id", ID, primary_key=True),
    sa.Column("course_version", ID, primary_key=True),
    sa.Column("source_id", ID, primary_key=True),
    sa.Column("source_version", ID, primary_key=True),
    sa.Column("simulation_only", sa.Boolean, nullable=False),
    sa.ForeignKeyConstraint(
        ["course_id", "course_version", "simulation_only"],
        ["course_versions.course_id", "course_versions.version", "course_versions.simulation_only"],
    ),
    sa.ForeignKeyConstraint(
        ["source_id", "source_version", "simulation_only"],
        ["document_versions.source_id", "document_versions.version",
         "document_versions.simulation_only"],
    ),
)

scenarios = sa.Table(
    "scenarios", metadata,
    sa.Column("course_id", ID, primary_key=True),
    sa.Column("course_version", ID, primary_key=True),
    sa.Column("scenario_id", ID, primary_key=True),
    sa.Column("policy", sa.JSON, nullable=False),
    sa.ForeignKeyConstraint(
        ["course_id", "course_version"], ["course_versions.course_id", "course_versions.version"]
    ),
)

steps = sa.Table(
    "procedure_steps", metadata,
    sa.Column("course_id", ID, primary_key=True),
    sa.Column("course_version", ID, primary_key=True),
    sa.Column("scenario_id", ID, primary_key=True),
    sa.Column("step_id", ID, primary_key=True),
    sa.Column("ordinal", sa.Integer, nullable=False),
    sa.Column("event", sa.String(150), nullable=False),
    sa.ForeignKeyConstraint(
        ["course_id", "course_version", "scenario_id"],
        ["scenarios.course_id", "scenarios.course_version", "scenarios.scenario_id"],
    ),
    sa.UniqueConstraint("course_id", "course_version", "scenario_id", "ordinal",
                        name="uq_step_order"),
    sa.CheckConstraint("ordinal >= 1", name="ck_step_ordinal"),
)

prerequisites = sa.Table(
    "step_prerequisites", metadata,
    sa.Column("course_id", ID, primary_key=True),
    sa.Column("course_version", ID, primary_key=True),
    sa.Column("scenario_id", ID, primary_key=True),
    sa.Column("step_id", ID, primary_key=True),
    sa.Column("required_step_id", ID, primary_key=True),
    sa.ForeignKeyConstraint(
        ["course_id", "course_version", "scenario_id", "step_id"],
        ["procedure_steps.course_id", "procedure_steps.course_version",
         "procedure_steps.scenario_id", "procedure_steps.step_id"],
    ),
    sa.ForeignKeyConstraint(
        ["course_id", "course_version", "scenario_id", "required_step_id"],
        ["procedure_steps.course_id", "procedure_steps.course_version",
         "procedure_steps.scenario_id", "procedure_steps.step_id"],
    ),
    sa.CheckConstraint("step_id <> required_step_id", name="ck_step_not_self"),
)

errors = sa.Table(
    "common_errors", metadata,
    sa.Column("course_id", ID, primary_key=True),
    sa.Column("course_version", ID, primary_key=True),
    sa.Column("scenario_id", ID, primary_key=True),
    sa.Column("error_code", ID, primary_key=True),
    sa.ForeignKeyConstraint(
        ["course_id", "course_version", "scenario_id"],
        ["scenarios.course_id", "scenarios.course_version", "scenarios.scenario_id"],
    ),
)

rules = sa.Table(
    "scoring_rules", metadata,
    sa.Column("course_id", ID, primary_key=True),
    sa.Column("course_version", ID, primary_key=True),
    sa.Column("scenario_id", ID, primary_key=True),
    sa.Column("rule_id", ID, primary_key=True),
    sa.Column("error_code", ID, nullable=False),
    sa.Column("score_delta", sa.Integer, nullable=False),
    sa.ForeignKeyConstraint(
        ["course_id", "course_version", "scenario_id", "error_code"],
        ["common_errors.course_id", "common_errors.course_version",
         "common_errors.scenario_id", "common_errors.error_code"],
    ),
    sa.CheckConstraint("score_delta BETWEEN -100 AND 0", name="ck_rule_delta"),
)
