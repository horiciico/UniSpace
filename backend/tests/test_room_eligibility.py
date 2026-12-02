"""Which rooms can replace the room of a bumped activity."""

import uuid

from sqlalchemy.orm import Session

from app.models import BoardType, Classroom
from app.room_eligibility import eligible_rooms


def make_room(db: Session, **kw) -> Classroom:
    tag = uuid.uuid4().hex[:8]
    values: dict = dict(name=f"E-{tag}", external_id=f"e-{tag}", capacity=30)
    values.update(kw)
    room = Classroom(**values)
    db.add(room)
    db.flush()
    return room


def eligible(
    db: Session,
    rooms: list[Classroom],
    seats: int | None,
    projector: bool,
    boards: tuple[BoardType, ...] = (),
) -> set:
    """Which of these rooms are eligible (the database may hold other rooms)."""
    found = {room.id for room in eligible_rooms(db, seats, projector, boards)}
    return {room.id for room in rooms if room.id in found}


def test_a_room_of_unknown_capacity_is_never_eligible(db: Session) -> None:
    known = make_room(db)
    unknown = make_room(db, capacity=None)

    assert eligible(db, [known, unknown], 10, False) == {known.id}
    assert eligible(db, [known, unknown], None, False) == {known.id}


def test_a_room_that_is_not_bookable_is_never_eligible(db: Session) -> None:
    open_room = make_room(db)
    closed = make_room(db, capacity=500, is_bookable=False)

    assert eligible(db, [open_room, closed], 10, False) == {open_room.id}
    assert eligible(db, [open_room, closed], None, False) == {open_room.id}


def test_capacity_must_be_at_least_the_required_seats(db: Session) -> None:
    smaller = make_room(db, capacity=29)
    exact = make_room(db, capacity=30)
    larger = make_room(db, capacity=31)

    assert eligible(db, [smaller, exact, larger], 30, False) == {exact.id, larger.id}


def test_a_required_projector_excludes_rooms_without_a_known_one(db: Session) -> None:
    with_one = make_room(db, has_projector=True)
    without = make_room(db, has_projector=False)
    unspecified = make_room(db, has_projector=None)
    rooms = [with_one, without, unspecified]

    assert eligible(db, rooms, 10, True) == {with_one.id}
    assert eligible(db, rooms, 10, False) == {room.id for room in rooms}


def test_required_boards_must_all_be_there_and_be_known(db: Session) -> None:
    both = make_room(db, board_types=[BoardType.WHITEBOARD, BoardType.SMARTBOARD])
    white_only = make_room(db, board_types=[BoardType.WHITEBOARD])
    none_set = make_room(db, board_types=None)
    no_board = make_room(db, board_types=[BoardType.NONE])
    rooms = [both, white_only, none_set, no_board]
    wanted = (BoardType.WHITEBOARD, BoardType.SMARTBOARD)

    assert eligible(db, rooms, 10, False, wanted) == {both.id}
    assert eligible(db, rooms, 10, False, (BoardType.WHITEBOARD,)) == {both.id, white_only.id}
    assert eligible(db, rooms, 10, False) == {room.id for room in rooms}
