"""classroom board types: a room can have several kinds of board

- classrooms.board_type (one enum value) becomes classrooms.board_types, an array of the same
  board_type enum. A room that had one value gets a list with that value; NULL stays NULL
  (unspecified).

Downgrade: each room keeps the first value of its list; the others are lost.

Revision ID: d6e1b8a3f492
Revises: c4f7a1e9d205
Create Date: 2026-12-02 12:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'd6e1b8a3f492'
down_revision: str | None = 'c4f7a1e9d205'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

board_type = postgresql.ENUM('whiteboard', 'blackboard', 'smartboard', 'none',
                             name='board_type', create_type=False)


def upgrade() -> None:
    op.add_column('classrooms', sa.Column('board_types', postgresql.ARRAY(board_type), nullable=True))
    op.execute('UPDATE classrooms SET board_types = ARRAY[board_type] WHERE board_type IS NOT NULL')
    op.drop_column('classrooms', 'board_type')


def downgrade() -> None:
    op.add_column('classrooms', sa.Column('board_type', board_type, nullable=True))
    op.execute('UPDATE classrooms SET board_type = board_types[1] WHERE board_types IS NOT NULL')
    op.drop_column('classrooms', 'board_types')
