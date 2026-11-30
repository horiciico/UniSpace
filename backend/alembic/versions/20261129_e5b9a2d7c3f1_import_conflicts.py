"""the conflicts found by an import, and which were accepted

Revision ID: e5b9a2d7c3f1
Revises: d8a4f1c6b2e7
Create Date: 2026-11-29

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "e5b9a2d7c3f1"
down_revision: str | None = "d8a4f1c6b2e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "import_conflicts",
        sa.Column("fingerprint", sa.String(length=40), nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=False),
        sa.Column("present", sa.Boolean(), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["accepted_by"],
            ["users.id"],
            name="fk_import_conflicts_accepted_by",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("fingerprint", name="pk_import_conflicts"),
    )


def downgrade() -> None:
    op.drop_table("import_conflicts")
