import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.enums import AnnouncementKind


class Announcement(Base):
    """A notice for some student groups and, usually, one subject (C-014, D-041). It informs
    only: it changes nothing in the timetable. A professor or an admin writes it; a class move or
    an exam makes one on its own (`is_automatic`). Who sees it is decided by its groups and its
    subject."""

    __tablename__ = "announcements"
    __table_args__ = (Index("ix_announcements_created_at", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL", name="fk_announcements_author")
    )
    kind: Mapped[AnnouncementKind] = mapped_column(
        Enum(
            AnnouncementKind,
            name="announcement_kind",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        )
    )
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(Text)
    subject_name: Mapped[str | None] = mapped_column(String(255))
    event_date: Mapped[date | None] = mapped_column(Date)
    is_automatic: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class AnnouncementGroup(Base):
    """A student group an announcement is for."""

    __tablename__ = "announcement_groups"
    __table_args__ = (Index("ix_announcement_groups_group_id", "group_id"),)

    announcement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE", name="fk_announcement_groups_ann"),
        primary_key=True,
    )
    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("student_groups.id", ondelete="CASCADE", name="fk_announcement_groups_group"),
        primary_key=True,
    )
