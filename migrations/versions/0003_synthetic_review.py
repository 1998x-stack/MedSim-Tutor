"""Create synthetic-only release and review history without changing draft tables."""

from alembic import op

from medsim.persistence.schema_review_v1 import events, releases

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create review tables in dependency order."""
    releases.create(op.get_bind())
    events.create(op.get_bind())


def downgrade() -> None:
    """Remove review data only; draft data remains in revision 0002."""
    events.drop(op.get_bind())
    releases.drop(op.get_bind())
