"""Shared rules for the timetable and the free-room search.

- Week 1 is the week that contains the start of the planning unit (D-014). Week numbers
  are counted per planning unit, because each faculty has its own semester dates.
- A recurring activity (specific_date NULL) happens on a day when its planning unit covers
  that day, the weekday matches day_of_week, and its parity matches the week number.
- A one-off activity (specific_date set) happens only on that date (D-008: ISO weekday).
- On a date inside an EXAM_SESSION or HOLIDAY academic period of its faculty's calendar, a weekly
  activity does not happen; one-off activities still do (D-028).
- Local dates and times are in Europe/Bucharest.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    AcademicPeriod,
    AcademicPeriodType,
    Activity,
    ActivityException,
    Parity,
    PlanningTimeUnit,
    Status,
)
from app.refusals import Reason

LOCAL_TZ = ZoneInfo("Europe/Bucharest")

# The advisory lock that makes "check for a clash, then save" one step (any fixed number that no
# other lock of this app uses).
SCHEDULE_LOCK = 2026113001


def lock_schedule(db: Session) -> None:
    """Held until the transaction ends, so two writes at once cannot both pass a clash check. Every
    write that books a room or places a class or an exam takes it before it checks."""
    db.execute(select(func.pg_advisory_xact_lock(SCHEDULE_LOCK)))


def _clock(minutes: int) -> time:
    return time(minutes // 60, minutes % 60)


# The university's modules: 90 minutes of teaching, then a 10-minute break.
# 08:00-09:30, 09:40-11:10, ... 19:40-21:10. A room is booked for whole modules only.
MODULES: tuple[tuple[time, time], ...] = tuple(
    (_clock(8 * 60 + index * 100), _clock(8 * 60 + index * 100 + 90)) for index in range(8)
)
MODULE_STARTS = frozenset(start for start, _ in MODULES)
MODULE_ENDS = frozenset(end for _, end in MODULES)
BOOKING_END = MODULES[-1][1]  # 21:10: no room can be booked after the last module


class NoModuleLeft(ValueError):
    """No module can be searched at this time: it is before the first module or after the last."""


def booking_window(start: time | None, end: time | None) -> tuple[time, time]:
    """The module interval a free-room search covers. Raises ValueError when it is not allowed.

    - No times: the module that contains now, or the next one during a break. Before the first
      module or after the last one nothing can be booked, and NoModuleLeft is raised.
    - start only: the same, from that time (so an exact local time gives its module).
    - start and end: from the start of one module to the end of another.
    """
    if end is None:
        if start is None:
            start = local_now().time().replace(second=0, microsecond=0)
            if start < MODULES[0][0]:
                raise NoModuleLeft("bookings open at 08:00 and close at 21:10")
        for module_start, module_end in MODULES:
            if start < module_end:
                return module_start, module_end
        raise NoModuleLeft("no module is left today: the last module ends at 21:10")
    if start is None:
        raise ValueError("start_time is needed with end_time")
    if end <= start:
        raise ValueError(Reason("endBeforeStart"))
    if start not in MODULE_STARTS or end not in MODULE_ENDS:
        raise ValueError(Reason("notModules"))
    return start, end


EXAM_DAY_START = time(8, 0)
EXAM_DAY_END = time(22, 0)  # EXAM_SESSION: half-hour steps from 08:00 to 22:00 (D-030)


def session_window(start: time, end: time) -> tuple[time, time]:
    """A booking or an exam in an exam session: starts and ends on :00 or :30, lasts at least one
    hour, between 08:00 and 22:00 (D-030). Raises ValueError otherwise."""
    if end <= start:
        raise ValueError(Reason("endBeforeStart"))
    for value in (start, end):
        if value.minute % 30 or value.second or value.microsecond:
            raise ValueError(Reason("halfHours"))
    if (end.hour * 60 + end.minute) - (start.hour * 60 + start.minute) < 60:
        raise ValueError(Reason("oneHour"))
    if start < EXAM_DAY_START or end > EXAM_DAY_END:
        raise ValueError(Reason("sessionHours"))
    return start, end


def validate_booking_times(
    period_type: AcademicPeriodType, start: time, end: time
) -> tuple[time, time]:
    """The times of a booking on a day of the given period type. Raises ValueError when refused.

    TEACHING: whole modules (booking_window). EXAM_SESSION: session_window. HOLIDAY: no booking.
    """
    if period_type == AcademicPeriodType.HOLIDAY:
        raise ValueError("Bookings are closed on holidays.")
    if period_type == AcademicPeriodType.TEACHING:
        return booking_window(start, end)
    return session_window(start, end)


def local_now() -> datetime:
    return datetime.now(LOCAL_TZ)


def local_today() -> date:
    return local_now().date()


def week_monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def week_number(unit_start: date, day: date) -> int:
    """1 for the week that contains unit_start, then 2, 3, ..."""
    return (week_monday(day) - week_monday(unit_start)).days // 7 + 1


def parity_for_week(number: int) -> Parity:
    """Odd weeks are ODD, even weeks are EVEN (D-014)."""
    return Parity.ODD if number % 2 == 1 else Parity.EVEN


@dataclass(frozen=True)
class Occurrence:
    """One activity on one date, with the day and times it really has (moved ones have new ones).

    unit_start and unit_id are the planning unit's (None for one-offs). start_time and end_time
    default to the activity's.
    """

    activity: Activity
    day: date
    unit_start: date | None = None
    unit_id: uuid.UUID | None = None
    start_time: time | None = None
    end_time: time | None = None

    def __post_init__(self) -> None:
        if self.start_time is None:
            object.__setattr__(self, "start_time", self.activity.start_time)
        if self.end_time is None:
            object.__setattr__(self, "end_time", self.activity.end_time)


def occurrences(db: Session, first: date, last: date, *conditions) -> list[Occurrence]:
    """Every occurrence that happens between first and last (both inclusive), with date and times.

    Q-017 (answered 2026-11-24): an activity with status CANCELLED does not happen, and an
    occurrence cancelled by an exception does not happen. A moved occurrence happens on its new
    date and at its new time, not at the old ones. A move is found from either date: an occurrence
    moved into the window from another day is included. A move to a day outside the window is
    left out. A move that is only a new time keeps the day. Moving rooms is not handled yet.

    `conditions` filter the activities (for example by room or group).
    """
    moves = db.scalars(
        select(ActivityException)
        .join(Activity, Activity.id == ActivityException.activity_id)
        .where(*conditions)
        .where(
            or_(
                ActivityException.original_date.between(first, last),
                ActivityException.new_date.between(first, last),
            )
        )
    ).all()
    found = _base_occurrences(db, first, last, *conditions)
    # Occurrences that move into the window come from their original day, outside it.
    for day in sorted({m.original_date for m in moves if not first <= m.original_date <= last}):
        keys = {m.activity_id for m in moves if m.original_date == day}
        found += [o for o in _base_occurrences(db, day, day, *conditions) if o.activity.id in keys]

    by_occurrence = {(m.activity_id, m.original_date): m for m in moves}
    result: list[Occurrence] = []
    for o in found:
        move = by_occurrence.get((o.activity.id, o.day))
        if move is None:
            if first <= o.day <= last:
                result.append(o)
            continue
        if move.is_cancelled:
            continue
        day = move.new_date or o.day
        if not (first <= day <= last):
            continue
        result.append(
            replace(
                o,
                day=day,
                start_time=move.new_start_time or o.start_time,
                end_time=move.new_end_time or o.end_time,
            )
        )
    return result


def _base_occurrences(db: Session, first: date, last: date, *conditions) -> list[Occurrence]:
    """The weekly and one-off occurrences by their own dates, before any exception."""
    stmt = (
        select(
            Activity,
            PlanningTimeUnit.id,
            PlanningTimeUnit.start_date,
            PlanningTimeUnit.end_date,
            PlanningTimeUnit.faculty_id,
        )
        .outerjoin(PlanningTimeUnit, PlanningTimeUnit.id == Activity.planning_time_unit_id)
        .options(joinedload(Activity.classroom))
        .where(*conditions)
        .where(Activity.status != Status.CANCELLED)
        .where(
            or_(
                Activity.specific_date.between(first, last),
                and_(
                    Activity.specific_date.is_(None),
                    PlanningTimeUnit.start_date <= last,
                    PlanningTimeUnit.end_date >= first,
                ),
            )
        )
    )
    suppressed = _weekly_suppression(db, first, last)
    found: list[Occurrence] = []
    for activity, unit_id, unit_start, unit_end, faculty_id in db.execute(stmt).all():
        if activity.specific_date is not None:  # the query kept only first..last
            if activity.specific_date.isoweekday() == activity.day_of_week:
                found.append(Occurrence(activity, activity.specific_date))
            continue
        # Only the unit's own days: `last` can be years past them (the conflict check goes up to
        # the latest dated class or booking, which may be a mistyped year).
        start = max(first, unit_start)
        for offset in range((min(last, unit_end) - start).days + 1):
            day = start + timedelta(days=offset)
            if day.isoweekday() != activity.day_of_week:
                continue
            if suppressed(day, faculty_id):
                continue
            if (
                activity.parity != Parity.ALL
                and parity_for_week(week_number(unit_start, day)) != activity.parity
            ):
                continue
            found.append(Occurrence(activity, day, unit_start, unit_id))
    return found


def _weekly_suppression(
    db: Session, first: date, last: date
) -> Callable[[date, uuid.UUID | None], bool]:
    """Whether a faculty's weekly courses are off on a day of first..last (D-028): the day is in
    an exam session or a holiday of that faculty's calendar. One query for the whole range."""
    periods = db.scalars(
        select(AcademicPeriod).where(
            AcademicPeriod.start_date <= last,
            AcademicPeriod.end_date >= first,
        )
    ).all()
    off: dict[tuple[uuid.UUID | None, date], bool] = {}
    for period in periods:
        start = max(period.start_date, first)
        # By offset: stepping a date past the last possible one would overflow.
        for offset in range((min(period.end_date, last) - start).days + 1):
            day = start + timedelta(days=offset)
            off[period.faculty_id, day] = period.type != AcademicPeriodType.TEACHING

    def is_off(day: date, faculty_id: uuid.UUID | None) -> bool:
        # The faculty's own period wins, also a teaching one over a shared holiday.
        own = off.get((faculty_id, day))
        return own if own is not None else off.get((None, day), False)

    return is_off


def week_info(unit_start: date, monday: date) -> tuple[int, Parity]:
    number = week_number(unit_start, monday)
    return number, parity_for_week(number)


def hhmm(value: time) -> str:
    return value.strftime("%H:%M")
