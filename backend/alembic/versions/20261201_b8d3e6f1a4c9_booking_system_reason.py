"""why a booking was changed automatically

Revision ID: b8d3e6f1a4c9
Revises: a2f7c9e4b1d8
Create Date: 2026-12-01

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b8d3e6f1a4c9"
down_revision: str | None = "a2f7c9e4b1d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

reason = sa.Enum("no_replacement", "room_taken", name="booking_system_reason")


def upgrade() -> None:
    reason.create(op.get_bind())
    op.add_column("bookings", sa.Column("system_reason", reason, nullable=True))


def downgrade() -> None:
    op.drop_column("bookings", "system_reason")
    reason.drop(op.get_bind())
