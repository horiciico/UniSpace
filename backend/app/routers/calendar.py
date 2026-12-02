"""The iCal export and the live feed (C-013, D-040): a student's timetable in a calendar app.

The download is for the signed-in user. The feed is public: calendar apps cannot send a cookie, so
the personal `ical_token` in the address is the only credential, and a wrong one is a 404.
"""

import secrets
import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.ical import build_calendar, feed_url, group_exists
from app.models import Classroom, PlanningTimeUnit, Role, User
from app.planning import local_today
from app.professors import get_professor_for_user

router = APIRouter(prefix="/api/calendar", tags=["calendar"])

MEDIA_TYPE = "text/calendar; charset=utf-8"
MAX_DAYS = 366
FEED_DAYS_BACK = 7
FEED_DAYS_AHEAD = 60


def _new_token() -> str:
    return secrets.token_urlsafe(24)  # 32 URL-safe characters


def _own_professor_id(db: Session, user: User) -> uuid.UUID | None:
    """A professor's own timetable is the classes they teach (C-009). None for anybody else, and
    for a professor who is not in the ULBS list (their calendar then holds only their bookings)."""
    if user.role != Role.PROFESSOR:
        return None
    professor = get_professor_for_user(db, user)
    return professor.id if professor else None


def _link(user: User) -> dict:
    assert user.ical_token is not None
    return {"token": user.ical_token, "url": feed_url(user.ical_token)}


@router.get("/export.ics")
def export_ics(
    start_date: date,
    end_date: date,
    include_bookings: bool = True,
    group_id: uuid.UUID | None = None,
    room_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """The timetable between two dates (both included) as a file. Default: the user's own group,
    or the classes a professor teaches."""
    if end_date < start_date:
        raise HTTPException(400, "end_date is before start_date")
    if (end_date - start_date).days >= MAX_DAYS:
        raise HTTPException(400, f"Ask for at most {MAX_DAYS} days")
    if room_id is not None:
        if db.get(Classroom, room_id) is None:
            raise HTTPException(404, "Room not found")
    elif group_id is not None or user.role != Role.PROFESSOR:
        group_id = group_id or user.study_formation_id
        if group_id is None:
            raise HTTPException(400, "Give a group_id or a room_id, or choose your group first")
        if not group_exists(db, group_id):
            raise HTTPException(404, "Group not found")
    body = build_calendar(
        db,
        start_date,
        end_date,
        group_id=group_id,
        room_id=room_id,
        professor_id=None if group_id or room_id else _own_professor_id(db, user),
        faculty_id=user.faculty_id,
        user_id=user.id,
        include_bookings=include_bookings,
    )
    return Response(
        body,
        media_type=MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="unispace-timetable.ics"'},
    )


@router.get("/semester")
def current_semester(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """The dates of the user's faculty's planning unit that covers today, for the page's
    "Current semester" choice. Both are null when there is none."""
    today = local_today()
    unit = None
    if user.faculty_id is not None:
        unit = db.scalars(
            select(PlanningTimeUnit)
            .where(
                PlanningTimeUnit.faculty_id == user.faculty_id,
                PlanningTimeUnit.start_date <= today,
                PlanningTimeUnit.end_date >= today,
            )
            .order_by(PlanningTimeUnit.start_date.desc())
            .limit(1)
        ).first()
    return {
        "start_date": unit.start_date.isoformat() if unit else None,
        "end_date": unit.end_date.isoformat() if unit else None,
    }


@router.get("/ical-token")
def get_ical_token(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """The user's personal feed address, made the first time it is asked for."""
    if user.ical_token is None:
        user.ical_token = _new_token()
        db.commit()
    return _link(user)


@router.post("/ical-token/regenerate")
def regenerate_ical_token(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    """A new address; the old one stops working at once."""
    user.ical_token = _new_token()
    db.commit()
    return _link(user)


@router.get("/feed/{token}.ics")
def feed(token: str, db: Session = Depends(get_db)) -> Response:
    """The live feed, signed by the token alone: the user's group timetable (a professor's own
    classes) and own bookings, from a week ago to sixty days ahead. Calendar apps reload it on their
    own schedule."""
    user = db.scalars(select(User).where(User.ical_token == token)).first()
    if user is None:
        raise HTTPException(404, "Not found")
    today = local_today()
    body = build_calendar(
        db,
        today - timedelta(days=FEED_DAYS_BACK),
        today + timedelta(days=FEED_DAYS_AHEAD),
        group_id=user.study_formation_id,
        professor_id=_own_professor_id(db, user),
        faculty_id=user.faculty_id,
        user_id=user.id,
    )
    return Response(
        body, media_type=MEDIA_TYPE, headers={"Cache-Control": "no-cache, must-revalidate"}
    )
