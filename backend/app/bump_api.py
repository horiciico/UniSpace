"""The priority bump at the HTTP edge (D-037): preview, confirm, commit.

An endpoint checks its input, then hands over the placement and the write. `?dry_run=true` answers
the plan and writes nothing. A write that would move or cancel something needs `allow_bump` and the
preview's `plan_token`; anything else answers 409 with the plan. The plan names titles, rooms and
times, never people, and never the pending requests.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from fastapi import BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.bump_commit import PlanOutdated, execute_bump_plan
from app.bump_engine import BumpPlan, Item, Placement, Slot
from app.bump_snapshot import dry_run
from app.models import Activity, Booking, Classroom
from app.planning import hhmm

CHANGED = "The plan changed since the preview. Nothing was saved."
NEEDS_CONFIRMATION = "Other bookings would have to move. Confirm the plan to continue."


class BumpFields(BaseModel):
    """What a write that can bump also accepts."""

    allow_bump: bool = False
    plan_token: str | None = None  # of the preview being confirmed


@dataclass(frozen=True)
class BumpOptions:
    dry_run: bool
    allow_bump: bool
    plan_token: str | None
    now: datetime
    background_tasks: BackgroundTasks

    @classmethod
    def of(
        cls, body: BumpFields, preview: bool, now: datetime, background_tasks: BackgroundTasks
    ) -> "BumpOptions":
        return cls(preview, body.allow_bump, body.plan_token, now, background_tasks)


class PlanAnswer(Exception):
    """Answer with the plan instead of writing: a preview (200) or a refusal (409)."""

    def __init__(self, status: int, body: dict) -> None:
        super().__init__(status)
        self.status = status
        self.body = body


def plan_token(plan: BumpPlan) -> str:
    """Changes exactly when what the initiator is shown would be carried out differently."""
    moves = sorted(
        [m.item.kind, str(m.item.id), str(m.item.day)]
        + [str(m.new.room_id), str(m.new.day), str(m.new.start), str(m.new.end)]
        for m in plan.moves
    )
    cancelled = sorted([c.item.kind, str(c.item.id), str(c.item.day)] for c in plan.cancellations)
    shown = json.dumps([plan.resolvable, plan.blocking_reason, moves, cancelled])
    return hashlib.sha256(shown.encode()).hexdigest()


def _slot_out(db: Session, slot: Slot) -> dict:
    room = db.get(Classroom, slot.room_id)
    assert room is not None
    return {
        "room_id": str(room.id),
        "room_name": room.name,
        "date": slot.day.isoformat(),
        "start_time": hhmm(slot.start),
        "end_time": hhmm(slot.end),
    }


def _item_out(db: Session, item: Item) -> dict:
    if item.kind == "booking":
        booking = db.get(Booking, item.id)
        assert booking is not None
        title = booking.title
    else:
        activity = db.get(Activity, item.id)
        assert activity is not None
        title = activity.name
    return {
        "kind": item.kind,
        "id": str(item.id),
        "title": title,
        "level": int(item.priority),
        "from": _slot_out(db, item.slot),
    }


def plan_out(db: Session, plan: BumpPlan) -> dict:
    return {
        "resolvable": plan.resolvable,
        "blocking_reason": plan.blocking_reason,
        "moves": [{**_item_out(db, m.item), "to": _slot_out(db, m.new)} for m in plan.moves],
        "cancellations": [_item_out(db, c.item) for c in plan.cancellations],
        "plan_token": plan_token(plan),
    }


def _refusal(db: Session, detail: str, plan: BumpPlan) -> PlanAnswer:
    return PlanAnswer(409, {"detail": detail, "plan": plan_out(db, plan)})


def check_plan(
    db: Session, placement: Placement, reasons: list[str], options: BumpOptions
) -> BumpPlan:
    """The plan, if the write may go ahead; else raises PlanAnswer. `reasons` are the clash texts
    of the endpoint's own check, kept as the refusal's `detail`."""
    plan = dry_run(db, placement, options.now)
    if options.dry_run:
        raise PlanAnswer(200, plan_out(db, plan))
    changed = options.plan_token not in (None, plan_token(plan))
    if plan.resolvable and not changed:
        if not (plan.moves or plan.cancellations):
            return plan
        if options.allow_bump and options.plan_token is not None:
            return plan
    fallback = plan.blocking_reason or NEEDS_CONFIRMATION
    detail = CHANGED if changed and plan.resolvable else " ".join(reasons) or fallback
    raise _refusal(db, detail, plan)


def settle[T](
    db: Session,
    placement: Placement,
    reasons: list[str],
    apply: Callable[[Session], T],
    options: BumpOptions,
) -> T:
    """Take the slot: carry out the plan with the write `apply` makes, and commit."""
    plan = check_plan(db, placement, reasons, options)
    try:
        result, _ = execute_bump_plan(
            db, placement, plan, apply, options.now, options.background_tasks
        )
    except PlanOutdated as outdated:
        raise _refusal(db, CHANGED, outdated.plan) from None
    return result
