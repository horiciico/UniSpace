"""ORM models. Import each model module here so Alembic sees it in Base.metadata."""

from app.models.academic_period import AcademicPeriod
from app.models.activity import Activity
from app.models.activity_exception import ActivityException
from app.models.activity_group import ActivityGroup
from app.models.announcement import Announcement, AnnouncementGroup
from app.models.booking import Booking
from app.models.classroom import Classroom
from app.models.enums import (
    AcademicPeriodType,
    ActivityType,
    AnnouncementKind,
    BoardType,
    BookingStatus,
    BookingSystemReason,
    InvitationStatus,
    Parity,
    PlanningUnitType,
    Priority,
    RequestStatus,
    Role,
    Status,
    booking_priority,
)
from app.models.faculty import Faculty
from app.models.import_conflict import ImportConflict
from app.models.import_run import ImportRun
from app.models.planning_time_unit import PlanningTimeUnit
from app.models.professor import Professor
from app.models.rule_change_request import RuleChangeRequest
from app.models.student_group import StudentGroup
from app.models.user import User
from app.models.user_invitation import UserInvitation

__all__ = [
    "AcademicPeriod",
    "AcademicPeriodType",
    "Activity",
    "ActivityException",
    "ActivityGroup",
    "ActivityType",
    "Announcement",
    "AnnouncementGroup",
    "AnnouncementKind",
    "Booking",
    "BoardType",
    "BookingStatus",
    "BookingSystemReason",
    "Classroom",
    "Faculty",
    "ImportConflict",
    "ImportRun",
    "InvitationStatus",
    "Parity",
    "PlanningTimeUnit",
    "PlanningUnitType",
    "Priority",
    "booking_priority",
    "Professor",
    "RequestStatus",
    "RuleChangeRequest",
    "Role",
    "Status",
    "StudentGroup",
    "User",
    "UserInvitation",
]
