"""users.ical_token: the secret in the address of a user's calendar feed (C-013, D-040)

- users.ical_token: nullable, unique. NULL until the user asks for their link.

Downgrade: the column (and its unique constraint) is dropped.

Revision ID: f2b9d4c7a601
Revises: e7a4c1d9b568
Create Date: 2026-12-03 12:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'f2b9d4c7a601'
down_revision: str | None = 'e7a4c1d9b568'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('users', sa.Column('ical_token', sa.String(length=64), nullable=True))
    op.create_unique_constraint('uq_users_ical_token', 'users', ['ical_token'])


def downgrade() -> None:
    op.drop_constraint('uq_users_ical_token', 'users', type_='unique')
    op.drop_column('users', 'ical_token')
