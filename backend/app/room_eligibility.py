"""Which rooms can replace the room of a bumped activity (D-036).

A replacement must be bookable and have a known capacity, even when no seat count is required; the
capacity must reach the required seats; a required projector must be known to be there. Whether the
room is free is not checked here.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Classroom


def eligible_rooms(
    db: Session, required_seats: int | None, needs_projector: bool
) -> list[Classroom]:
    """The rooms that meet the requirements, by name. required_seats None = no minimum."""
    stmt = select(Classroom).where(Classroom.is_bookable.is_(True), Classroom.capacity.is_not(None))
    if required_seats is not None:
        stmt = stmt.where(Classroom.capacity >= required_seats)
    if needs_projector:
        stmt = stmt.where(Classroom.has_projector.is_(True))
    return list(db.scalars(stmt.order_by(Classroom.name)).all())
