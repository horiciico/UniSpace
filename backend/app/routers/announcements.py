"""Announcements (C-014, D-041): /api/announcements. Signed in only; what is returned depends on the
user (see app/announcements.py)."""

import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app import announcements
from app.auth import get_current_user
from app.bump_emails import queue_announcement_emails
from app.db import get_db
from app.models import AnnouncementKind, User

router = APIRouter(prefix="/api/announcements", tags=["announcements"])


class AnnouncementIn(BaseModel):
    subject_name: str | None = Field(default=None, max_length=255)
    group_ids: list[uuid.UUID]
    kind: Literal["note", "cancelled", "room_changed"]
    title: str = Field(max_length=150)
    message: str = Field(max_length=2000)
    event_date: date | None = None

    @field_validator("title", "message")
    @classmethod
    def trimmed_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("cannot be blank")
        return value

    @field_validator("title")
    @classmethod
    def one_line(cls, value: str) -> str:
        # The title is the email subject; a line break would make every email fail.
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("must be on one line")
        return value


@router.get("")
def list_announcements(
    kind: AnnouncementKind | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    group_id: uuid.UUID | None = None,
    limit: int = Query(announcements.DEFAULT_LIMIT, ge=1, le=announcements.MAX_LIMIT),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    """The announcements this user may see, newest first."""
    return announcements.list_visible(db, user, kind, date_from, date_to, group_id, limit)


@router.post("", status_code=201)
def post_announcement(
    body: AnnouncementIn,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Post an announcement (a professor for their subjects, an admin for any group) and email the
    students of its groups once."""
    row = announcements.post(
        db,
        user,
        AnnouncementKind(body.kind),
        body.title,
        body.message,
        body.subject_name,
        body.group_ids,
        body.event_date,
    )
    queue_announcement_emails(db, row, user.name, background_tasks)
    return announcements.to_out(db, [row], user)[0]


@router.delete("/{announcement_id}", status_code=204)
def delete_announcement(
    announcement_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    announcements.delete(db, user, announcement_id)
    return Response(status_code=204)
