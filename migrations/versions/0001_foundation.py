"""Initial database revision; no clinical or personal data tables yet."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create service metadata."""
    op.create_table(
        "service_metadata",
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
    )


def downgrade() -> None:
    """Remove initial service metadata."""
    op.drop_table("service_metadata")
