"""booking priority; room requirements on bookings and activities

Revision ID: a2f7c9e4b1d8
Revises: e5b9a2d7c3f1
Create Date: 2026-12-01

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a2f7c9e4b1d8"
down_revision: str | None = "e5b9a2d7c3f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bookings",
        sa.Column("priority", sa.SmallInteger(), server_default=sa.text("1"), nullable=False),
    )
    # The role at the time of an existing booking was never stored, so today's role is used.
    # ADMIN = 3 (faculty event), STUDENT_ORG = 2, everyone else keeps 1.
    op.execute(
        "UPDATE bookings SET priority = CASE users.role::text "
        "WHEN 'ADMIN' THEN 3 WHEN 'STUDENT_ORG' THEN 2 ELSE 1 END "
        "FROM users WHERE users.id = bookings.user_id"
    )
    op.create_check_constraint("ck_booking_priority", "bookings", "priority BETWEEN 1 AND 3")
    for table, check in (
        ("bookings", "ck_booking_required_seats"),
        ("activities", "ck_activity_required_seats"),
    ):
        op.add_column(table, sa.Column("required_seats", sa.Integer(), nullable=True))
        op.add_column(table, sa.Column("needs_projector", sa.Boolean(), nullable=True))
        op.create_check_constraint(check, table, "required_seats > 0")


def downgrade() -> None:
    for table, check in (
        ("activities", "ck_activity_required_seats"),
        ("bookings", "ck_booking_required_seats"),
    ):
        op.drop_constraint(check, table, type_="check")
        op.drop_column(table, "needs_projector")
        op.drop_column(table, "required_seats")
    op.drop_constraint("ck_booking_priority", "bookings", type_="check")
    op.drop_column("bookings", "priority")
