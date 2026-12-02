"""Which rooms can replace the room of a bumped activity (D-036).

A replacement must be bookable and have a known capacity, even when no seat count is required; the
capacity must reach the required seats; a required projector must be known to be there; and every
required board kind must be known to be there. Whether the room is free is not checked here.
"""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BoardType, Classroom


def eligible_rooms(
    db: Session,
    required_seats: int | None,
    needs_projector: bool,
    needs_boards: Sequence[BoardType] = (),
) -> list[Classroom]:
    """The rooms that meet the requirements, by name. required_seats None = no minimum."""
    stmt = select(Classroom).where(Classroom.is_bookable.is_(True), Classroom.capacity.is_not(None))
    if required_seats is not None:
        stmt = stmt.where(Classroom.capacity >= required_seats)
    if needs_projector:
        stmt = stmt.where(Classroom.has_projector.is_(True))
    if needs_boards:
        stmt = stmt.where(Classroom.board_types.contains(list(needs_boards)))
    return list(db.scalars(stmt.order_by(Classroom.name)).all())
