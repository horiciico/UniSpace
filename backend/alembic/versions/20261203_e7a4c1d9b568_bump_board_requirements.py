"""bump replacement rooms: the board kinds an activity or booking needs (D-036)

- activities.needs_boards and bookings.needs_boards: an array of the board_type enum, nullable.
  NULL = the boards of the room the item is in (the same rule as required_seats and
  needs_projector); an empty list = no board needed.

Nothing is backfilled: NULL keeps reading the current room.

Downgrade: the two columns are dropped.

Revision ID: e7a4c1d9b568
Revises: d6e1b8a3f492
Create Date: 2026-12-03 09:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'e7a4c1d9b568'
down_revision: str | None = 'd6e1b8a3f492'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

board_type = postgresql.ENUM('whiteboard', 'blackboard', 'smartboard', 'none',
                             name='board_type', create_type=False)


def upgrade() -> None:
    for table in ('activities', 'bookings'):
        op.add_column(table, sa.Column('needs_boards', postgresql.ARRAY(board_type), nullable=True))


def downgrade() -> None:
    for table in ('bookings', 'activities'):
        op.drop_column(table, 'needs_boards')
