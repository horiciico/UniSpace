"""Announcements (C-014, D-041): who may post, who sees which, and the automatic ones.

An announcement is for some student groups and usually one subject. A student sees those for their
study formation; a professor those about the subjects they teach, and their own; an admin all; a
student organization none. The rule is in `visible_condition` and nowhere else.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import ColumnElement, false, or_, select
from sqlalchemy.orm import Session

from app.email_service import Where
from app.exams import professor_subjects
from app.models import (
    Activity,
    ActivityGroup,
    Announcement,
    AnnouncementGroup,
    AnnouncementKind,
    Classroom,
    Role,
    StudentGroup,
    User,
)
from app.professors import get_professor_for_user

logger = logging.getLogger(__name__)

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


def visible_condition(db: Session, user: User) -> ColumnElement[bool]:
    """The rows of `announcements` this user may see (SQL condition)."""
    if user.role == Role.ADMIN:
        return Announcement.id.is_not(None)
    if user.role == Role.STUDENT:
        if user.study_formation_id is None:
            return false()
        return Announcement.id.in_(
            select(AnnouncementGroup.announcement_id).where(
                AnnouncementGroup.group_id == user.study_formation_id
            )
        )
    if user.role == Role.PROFESSOR:
        professor = get_professor_for_user(db, user)
        names = [s["name"] for s in professor_subjects(db, professor)] if professor else []
        return or_(Announcement.author_id == user.id, Announcement.subject_name.in_(names))
    return false()


def _group_names(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    names: dict[uuid.UUID, list[str]] = {announcement_id: [] for announcement_id in ids}
    if ids:
        for announcement_id, name in db.execute(
            select(AnnouncementGroup.announcement_id, StudentGroup.name)
            .join(StudentGroup, StudentGroup.id == AnnouncementGroup.group_id)
            .where(AnnouncementGroup.announcement_id.in_(ids))
            .order_by(StudentGroup.name)
        ):
            names[announcement_id].append(name)
    return names


def to_out(db: Session, rows: list[Announcement], user: User) -> list[dict]:
    names = _group_names(db, [row.id for row in rows])
    author_ids = {row.author_id for row in rows if row.author_id}
    authors = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_(author_ids)))}
    return [
        {
            "id": str(row.id),
            "kind": row.kind.value,
            "title": row.title,
            "message": row.body,
            "subject_name": row.subject_name,
            "groups": names[row.id],
            "event_date": row.event_date.isoformat() if row.event_date else None,
            "is_automatic": row.is_automatic,
            "author_name": authors.get(row.author_id) if row.author_id else None,
            "created_at": row.created_at.isoformat(),
            "can_delete": user.role == Role.ADMIN or row.author_id == user.id,
        }
        for row in rows
    ]


def list_visible(
    db: Session,
    user: User,
    kind: AnnouncementKind | None,
    date_from: date | None,
    date_to: date | None,
    group_id: uuid.UUID | None,
    limit: int,
) -> list[dict]:
    """What the user may see, newest first."""
    stmt = select(Announcement).where(visible_condition(db, user))
    if kind is not None:
        stmt = stmt.where(Announcement.kind == kind)
    if date_from is not None:
        stmt = stmt.where(Announcement.event_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Announcement.event_date <= date_to)
    if group_id is not None:
        stmt = stmt.where(
            Announcement.id.in_(
                select(AnnouncementGroup.announcement_id).where(
                    AnnouncementGroup.group_id == group_id
                )
            )
        )
    stmt = stmt.order_by(Announcement.created_at.desc(), Announcement.id).limit(limit)
    return to_out(db, list(db.scalars(stmt)), user)


def _targets(
    db: Session, user: User, subject: str | None, group_ids: list[uuid.UUID]
) -> list[uuid.UUID]:
    """The groups a user may post to (HTTPException otherwise), without repeats."""
    if user.role not in (Role.ADMIN, Role.PROFESSOR):
        raise HTTPException(403, "Only professors and administrators post announcements.")
    chosen = list(dict.fromkeys(group_ids))
    if not chosen:
        raise HTTPException(400, "Choose at least one group.")
    if user.role == Role.ADMIN:
        known = set(db.scalars(select(StudentGroup.id).where(StudentGroup.id.in_(chosen))))
        if known != set(chosen):
            raise HTTPException(404, "Group not found.")
        return chosen
    professor = get_professor_for_user(db, user)
    if professor is None:
        raise HTTPException(403, "Your account is not linked to a professor profile.")
    if not subject:
        raise HTTPException(400, "Choose one of your subjects.")
    found = next((s for s in professor_subjects(db, professor) if s["name"] == subject), None)
    if found is None:
        raise HTTPException(400, "You do not teach that subject.")
    allowed = {group["id"] for group in found["groups"]}
    if any(str(group_id) not in allowed for group_id in chosen):
        raise HTTPException(400, "A chosen group does not take that subject.")
    return chosen


def post(
    db: Session,
    user: User,
    kind: AnnouncementKind,
    title: str,
    message: str,
    subject_name: str | None,
    group_ids: list[uuid.UUID],
    event_date: date | None,
) -> Announcement:
    """A hand-written announcement, committed. Raises HTTPException if the user may not post it."""
    subject = subject_name.strip() if subject_name and subject_name.strip() else None
    targets = _targets(db, user, subject, group_ids)
    return _write(db, user, kind, title, message, subject, targets, event_date, False)


def _write(
    db: Session,
    author: User,
    kind: AnnouncementKind,
    title: str,
    message: str,
    subject_name: str | None,
    group_ids: list[uuid.UUID],
    event_date: date | None,
    automatic: bool,
) -> Announcement:
    row = Announcement(
        author_id=author.id,
        kind=kind,
        title=title,
        body=message,
        subject_name=subject_name,
        event_date=event_date,
        is_automatic=automatic,
        created_at=datetime.now().astimezone(),
    )
    db.add(row)
    db.flush()
    for group_id in group_ids:
        db.add(AnnouncementGroup(announcement_id=row.id, group_id=group_id))
    db.commit()
    return row


def delete(db: Session, user: User, announcement_id: uuid.UUID) -> None:
    """Delete an announcement of the user's own, or any one for an admin."""
    row = db.get(Announcement, announcement_id)
    if row is None:
        raise HTTPException(404, "Announcement not found.")
    if user.role != Role.ADMIN and row.author_id != user.id:
        raise HTTPException(403, "Only its author or an administrator can delete it.")
    db.delete(row)
    db.commit()


# ---- The automatic ones (D-041) ----------------------------------------------------------------


def _activity_groups(db: Session, activity_id: uuid.UUID) -> list[uuid.UUID]:
    return list(
        db.scalars(select(ActivityGroup.group_id).where(ActivityGroup.activity_id == activity_id))
    )


def _where(db: Session, activity: Activity, day: date) -> Where:
    room = db.get(Classroom, activity.classroom_id)
    assert room is not None and activity.start_time and activity.end_time
    return Where(room.name, day, activity.start_time, activity.end_time)


def announce_move(
    db: Session, source_id: uuid.UUID, original_date: date, moved: Activity, author: User
) -> None:
    """After a professor moved one occurrence: tell the groups of the class. No email goes out
    here: the move already emails its students."""
    source = db.get(Activity, source_id)
    assert source is not None and moved.specific_date is not None
    old = _where(db, source, original_date)
    new = _where(db, moved, moved.specific_date)
    message = (
        f"Activitatea a fost mutată din {old} în {new}.\n"
        f"The activity was moved from {old} to {new}."
    )
    _write(
        db,
        author,
        AnnouncementKind.MOVED,
        moved.name[:150],
        message,
        moved.name,
        _activity_groups(db, moved.id),
        moved.specific_date,
        True,
    )


def announce_exam(db: Session, exam: Activity, author: User) -> None:
    """After a professor scheduled an exam: tell its groups."""
    assert exam.specific_date is not None
    where = _where(db, exam, exam.specific_date)
    message = f"Examen programat: {where}.\nExam scheduled: {where}."
    _write(
        db,
        author,
        AnnouncementKind.EXAM,
        exam.name[:150],
        message,
        exam.name,
        _activity_groups(db, exam.id),
        exam.specific_date,
        True,
    )


def safely(db: Session, action: Callable[..., None], *args) -> None:
    """Run an automatic announcement after the change it is about is saved. It can never fail the
    request: a problem is logged with its type only, and the session is reset."""
    try:
        action(db, *args)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.error("An automatic announcement was not saved (%s).", type(exc).__name__)
