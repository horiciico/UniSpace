import enum


class Role(enum.StrEnum):
    STUDENT = "STUDENT"
    PROFESSOR = "PROFESSOR"
    STUDENT_ORG = "STUDENT_ORG"
    ADMIN = "ADMIN"


class ActivityType(enum.StrEnum):
    COURSE = "COURSE"
    LAB = "LAB"
    SEMINAR = "SEMINAR"
    EXAM = "EXAM"
    RESERVATION = "RESERVATION"


class Parity(enum.StrEnum):
    ALL = "ALL"
    EVEN = "EVEN"
    ODD = "ODD"
    CUSTOM = "CUSTOM"  # not usable yet: blocked by a CHECK until the customization flow exists


class Status(enum.StrEnum):
    APPROVED = "APPROVED"
    BUMPED_PENDING = "BUMPED_PENDING"
    CANCELLED = "CANCELLED"


class InvitationStatus(enum.StrEnum):
    """Lowercase, as the user_invitations.status values (step 1 of the admin Users tab)."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    REVOKED = "revoked"


class PlanningUnitType(enum.StrEnum):
    SEMESTER = "SEMESTER"
    MODULE = "MODULE"


class RequestStatus(enum.StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class BookingStatus(enum.StrEnum):
    """Lowercase values, as confirmed for the bookings table. Only `approved` blocks a slot."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class BookingSystemReason(enum.StrEnum):
    """Why the system changed a booking. The frontend shows the text in the chosen language."""

    NO_REPLACEMENT = "no_replacement"  # bumped, and nothing else was free: cancelled
    ROOM_TAKEN = "room_taken"  # a pending request whose room was taken: rejected


class AnnouncementKind(enum.StrEnum):
    """What an announcement is about. The first three are written by hand; `moved` and `exam` are
    made on their own when a professor moves a class or schedules an exam (D-041)."""

    NOTE = "note"
    CANCELLED = "cancelled"
    ROOM_CHANGED = "room_changed"
    MOVED = "moved"
    EXAM = "exam"


class BoardType(enum.StrEnum):
    """Lowercase values, as in classrooms.board_types (admin-managed, never set by the ETL)."""

    WHITEBOARD = "whiteboard"
    BLACKBOARD = "blackboard"
    SMARTBOARD = "smartboard"
    NONE = "none"


class Priority(enum.IntEnum):
    """Higher number wins a bump: course > exam > faculty event > student org > student (D-035).
    COURSE covers every didactic activity: course, lab and seminar."""

    STUDENT = 1
    STUDENT_ORG = 2
    FACULTY_EVENT = 3
    EXAM = 4
    COURSE = 5


def booking_priority(role: Role) -> Priority:
    """The priority a room booking gets from its owner's role when it is made (D-035). A professor's
    own room request counts as a student's."""
    if role == Role.ADMIN:
        return Priority.FACULTY_EVENT
    if role == Role.STUDENT_ORG:
        return Priority.STUDENT_ORG
    return Priority.STUDENT


class AcademicPeriodType(enum.StrEnum):
    """What a date range of the academic calendar is (D-027)."""

    TEACHING = "TEACHING"
    EXAM_SESSION = "EXAM_SESSION"
    HOLIDAY = "HOLIDAY"
