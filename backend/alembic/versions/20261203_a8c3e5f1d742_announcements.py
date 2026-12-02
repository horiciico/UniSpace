"""announcements: notices for student groups and a subject (C-014, D-041)

- announcement_kind enum: note, cancelled, room_changed (written by hand), moved, exam (made on
  their own when a professor moves a class or schedules an exam).
- announcements: author (kept as NULL if the user goes), kind, title, body, subject name, optional
  date, is_automatic, created_at.
- announcement_groups: the groups an announcement is for (deleted with the announcement or group).

Downgrade: both tables and the enum are dropped.

Revision ID: a8c3e5f1d742
Revises: f2b9d4c7a601
Create Date: 2026-12-03 15:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'a8c3e5f1d742'
down_revision: str | None = 'f2b9d4c7a601'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

kind = postgresql.ENUM('note', 'cancelled', 'room_changed', 'moved', 'exam',
                       name='announcement_kind', create_type=False)


def upgrade() -> None:
    kind.create(op.get_bind(), checkfirst=True)
    op.create_table(
        'announcements',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('author_id', sa.Uuid(), nullable=True),
        sa.Column('kind', kind, nullable=False),
        sa.Column('title', sa.String(length=150), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('subject_name', sa.String(length=255), nullable=True),
        sa.Column('event_date', sa.Date(), nullable=True),
        sa.Column('is_automatic', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'),
                  nullable=False),
        sa.ForeignKeyConstraint(['author_id'], ['users.id'], name='fk_announcements_author',
                                ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_announcements_created_at', 'announcements', ['created_at'])
    op.create_table(
        'announcement_groups',
        sa.Column('announcement_id', sa.Uuid(), nullable=False),
        sa.Column('group_id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['announcement_id'], ['announcements.id'],
                                name='fk_announcement_groups_ann', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['group_id'], ['student_groups.id'],
                                name='fk_announcement_groups_group', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('announcement_id', 'group_id'),
    )
    op.create_index('ix_announcement_groups_group_id', 'announcement_groups', ['group_id'])


def downgrade() -> None:
    op.drop_index('ix_announcement_groups_group_id', table_name='announcement_groups')
    op.drop_table('announcement_groups')
    op.drop_index('ix_announcements_created_at', table_name='announcements')
    op.drop_table('announcements')
    kind.drop(op.get_bind(), checkfirst=True)
