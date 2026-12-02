import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.classroom import BOARD_TYPES
from app.models.enums import BoardType, BookingStatus, BookingSystemReason, Priority


class Booking(Base):
    """A room request made by a student or student organization, separate from the ULBS schedule."""

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("start_time < end_time", name="ck_booking_time_order"),
        # A decision message is at most 100 characters.
        CheckConstraint(
            "decision_message IS NULL OR char_length(decision_message) <= 100",
            name="ck_booking_decision_message_length",
        ),
        # A booking is a faculty event, a student organization's or a student's (D-035).
        CheckConstraint("priority BETWEEN 1 AND 3", name="ck_booking_priority"),
        CheckConstraint("required_seats > 0", name="ck_booking_required_seats"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    classroom_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("classrooms.id", ondelete="RESTRICT"), index=True
    )
    specific_date: Mapped[date] = mapped_column(Date, index=True)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[BookingStatus] = mapped_column(
        Enum(
            BookingStatus,
            name="booking_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        default=BookingStatus.PENDING,
        server_default=BookingStatus.PENDING.value,
        index=True,
    )
    # Taken from the owner's role when the booking is made (booking_priority, D-035).
    priority: Mapped[int] = mapped_column(
        SmallInteger, default=Priority.STUDENT, server_default=text("1")
    )
    # What a replacement room needs (D-036). NULL = what the current room has.
    required_seats: Mapped[int | None] = mapped_column(Integer)
    needs_projector: Mapped[bool | None] = mapped_column(Boolean)
    # The board kinds a replacement room must all have. NULL = the current room's; [] = none.
    needs_boards: Mapped[list[BoardType] | None] = mapped_column(BOARD_TYPES)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    # The admin's decision (issue #23): who decided, when, and an optional message to the requester.
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL", name="fk_bookings_decided_by")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    decision_message: Mapped[str | None] = mapped_column(Text)
    # Set when the system changed the booking (a priority bump), instead of a message.
    system_reason: Mapped[BookingSystemReason | None] = mapped_column(
        Enum(
            BookingSystemReason,
            name="booking_system_reason",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        )
    )
