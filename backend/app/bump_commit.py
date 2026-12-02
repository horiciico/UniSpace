"""Committing a bump plan in one transaction (D-037).

Under the schedule lock the previewed rows are locked and the dry run is made again; if what the
initiator saw no longer holds, nothing is written. Then the bumps, the pending rejections and the
initiator's own write are saved together, or not at all.
"""

import uuid
from collections.abc import Callable
from datetime import datetime

from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bump_emails import queue_bump_emails
from app.bump_engine import BumpPlan, Item, Placement, PlannedMove
from app.bump_snapshot import dry_run
from app.models import Activity, BoardType, Booking, BookingStatus, BookingSystemReason, Status
from app.planning import LOCAL_TZ, lock_schedule


class PlanOutdated(Exception):
    """The plan is not what was previewed, or cannot be carried out now. `plan` is the new one."""

    def __init__(self, plan: BumpPlan) -> None:
        super().__init__("The plan changed since it was previewed.")
        self.plan = plan


def execute_bump_plan[T](
    db: Session,
    placement: Placement,
    plan: BumpPlan,
    apply: Callable[[Session], T],
    now: datetime,
    background_tasks: BackgroundTasks,
) -> tuple[T, BumpPlan]:
    """Carry out `plan` and the initiator's write, and commit. `apply` makes that write without
    committing. Returns what `apply` returned and the plan that was carried out (for the emails:
    its moves keep the old slots). Raises PlanOutdated, and rolls back on any error. The emails
    are queued only once the commit has succeeded."""
    try:
        lock_schedule(db)
        _lock_rows(db, plan)
        db.expire_all()  # read again what was read before the lock
        fresh = dry_run(db, placement, now)
        if not fresh.resolvable or _previewed(fresh) != _previewed(plan):
            raise PlanOutdated(fresh)
        decided_at = now.astimezone(LOCAL_TZ).replace(tzinfo=None)
        for move in fresh.moves:
            _move(db, move)
        for cancellation in fresh.cancellations:
            _close(
                _booking(db, cancellation.item.id),
                BookingStatus.CANCELLED,
                BookingSystemReason.NO_REPLACEMENT,
                decided_at,
            )
        _reject_pending(db, fresh.pending_rejections, decided_at)
        db.flush()
        result = apply(db)
        db.commit()
    except BaseException:
        db.rollback()
        raise
    queue_bump_emails(db, fresh, background_tasks)
    return result, fresh


def _previewed(plan: BumpPlan) -> tuple:
    """What the initiator is shown. Pending requests are not, so they do not count."""
    return (
        frozenset((move.item.key, move.new) for move in plan.moves),
        frozenset(cancellation.item.key for cancellation in plan.cancellations),
    )


def _lock_rows(db: Session, plan: BumpPlan) -> None:
    """Row locks, so a write that does not take the schedule lock waits too."""
    items = [m.item for m in plan.moves] + [c.item for c in plan.cancellations]
    items += plan.pending_rejections
    for kind, model in (("activity", Activity), ("booking", Booking)):
        ids = {item.id for item in items if item.kind == kind}
        if ids:
            db.execute(
                select(model.id).where(model.id.in_(ids)).order_by(model.id).with_for_update()
            )


def _booking(db: Session, booking_id: uuid.UUID) -> Booking:
    booking = db.get(Booking, booking_id)
    assert booking is not None  # the dry run just read it, under the lock
    return booking


def _move(db: Session, move: PlannedMove) -> None:
    item, new = move.item, move.new
    row: Activity | Booking
    if item.kind == "booking":
        row = _booking(db, item.id)
    else:
        activity = db.get(Activity, item.id)
        assert activity is not None
        # Only one-off activities can rank below a class, and only those can be rewritten here.
        if activity.specific_date != item.day:
            raise RuntimeError("A weekly activity cannot be bumped.")
        activity.day_of_week = new.day.isoweekday()
        activity.status = Status.APPROVED
        activity.is_manually_modified = True
        row = activity
    row.classroom_id = new.room_id
    row.specific_date = new.day
    row.start_time = new.start
    row.end_time = new.end
    # What it needed before the move (D-036). 1 = no minimum, so the new room's size is not taken.
    row.required_seats = item.seats if item.seats is not None else 1
    row.needs_projector = item.projector
    # In the order of BoardType; [] = no board needed, so the new room's boards are not taken.
    row.needs_boards = [kind for kind in BoardType if kind.value in item.boards]


def _close(
    booking: Booking,
    status: BookingStatus,
    reason: BookingSystemReason,
    decided_at: datetime,
) -> None:
    booking.status = status
    booking.system_reason = reason
    booking.decision_message = None
    booking.decided_by_id = None
    booking.decided_at = decided_at


def _reject_pending(db: Session, items: list[Item], decided_at: datetime) -> None:
    if not items:
        return
    # Locked and filtered again: an owner may have cancelled one in the meantime.
    still_pending = db.scalars(
        select(Booking)
        .where(
            Booking.id.in_([item.id for item in items]),
            Booking.status == BookingStatus.PENDING,
        )
        .order_by(Booking.id)
        .with_for_update()
    ).all()
    for booking in still_pending:
        _close(booking, BookingStatus.REJECTED, BookingSystemReason.ROOM_TAKEN, decided_at)
