"""Create version-scoped, draft-only knowledge and curriculum tables."""

from alembic import op

from medsim.persistence.schema_v1 import metadata

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create frozen schema in foreign-key dependency order."""
    metadata.create_all(op.get_bind(), checkfirst=False)


def downgrade() -> None:
    """Drop only tables owned by this revision in reverse order."""
    metadata.drop_all(op.get_bind(), checkfirst=False)
