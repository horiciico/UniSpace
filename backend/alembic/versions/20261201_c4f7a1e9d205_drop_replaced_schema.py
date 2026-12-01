"""Drop what replaced designs left behind

Revision ID: c4f7a1e9d205
Revises: b8d3e6f1a4c9
Create Date: 2026-12-01

The first `invitations` table (user_invitations replaced it, D-025), the answer-by-deadline bump
columns of `activities` (D-037 has no deadline) and `activities.group_id` (activity_groups holds
every group). Dropping a column also drops its index and foreign key.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "c4f7a1e9d205"
down_revision: str | None = "b8d3e6f1a4c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = (
    "group_id",
    "alt_classroom_id",
    "alt_start_datetime",
    "alt_end_datetime",
    "bumped_date",
    "bump_decision_deadline",
)


def upgrade() -> None:
    # A group stored only on the row would be lost: link it first.
    op.execute(
        "INSERT INTO activity_groups (activity_id, group_id) "
        "SELECT id, group_id FROM activities WHERE group_id IS NOT NULL "
        "ON CONFLICT DO NOTHING"
    )
    for column in _COLUMNS:
        op.drop_column("activities", column)
    op.drop_table("invitations")


def downgrade() -> None:
    op.create_table(
        "invitations",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("role", postgresql.ENUM(name="role", create_type=False), nullable=False),
        sa.Column("is_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint("email = lower(email)", name="ck_invitation_email_lowercase"),
        sa.PrimaryKeyConstraint("id", name="invitation_pkey"),
        sa.UniqueConstraint("email", name="invitation_email_key"),
    )
    op.add_column("activities", sa.Column("group_id", sa.Uuid()))
    op.add_column("activities", sa.Column("alt_classroom_id", sa.Uuid()))
    op.add_column("activities", sa.Column("alt_start_datetime", sa.DateTime()))
    op.add_column("activities", sa.Column("alt_end_datetime", sa.DateTime()))
    op.add_column("activities", sa.Column("bumped_date", sa.Date()))
    op.add_column("activities", sa.Column("bump_decision_deadline", sa.DateTime()))
    op.create_foreign_key(
        "activity_group_id_fkey",
        "activities",
        "student_groups",
        ["group_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "activity_alt_classroom_id_fkey",
        "activities",
        "classrooms",
        ["alt_classroom_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_activity_group_day", "activities", ["group_id", "day_of_week"])
    # The row's group was the one with the lowest ULBS id.
    op.execute(
        "UPDATE activities a SET group_id = ("
        "SELECT g.id FROM activity_groups l JOIN student_groups g ON g.id = l.group_id "
        "WHERE l.activity_id = a.id ORDER BY g.external_id, g.id LIMIT 1)"
    )
