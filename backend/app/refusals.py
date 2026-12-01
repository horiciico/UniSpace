"""The refusals and busy reasons the move and exam dialogs show, each with a code.

The English text stays the answer's `detail`; the code and its values let the frontend say it in
the selected language (`refusal.<code>` in both dictionaries, with the same placeholders).
"""

from fastapi import HTTPException

TEXTS = {
    "activityNotFound": "Activity not found.",
    "notYourActivity": "You can only move your own activities.",
    "newDatePast": "The new date is in the past.",
    "endBeforeStart": "end_time must be after start_time",
    "notModules": "a booking starts at the start of a module and ends at the end of a module",
    "roomNotFound": "Room not found.",
    "roomNotBookable": "This room cannot be booked.",
    "moveOntoHoliday": "The new date is a holiday. A class cannot be moved to it.",
    "moveIntoSession": "The new date is in an exam session. A class cannot be moved to it.",
    "examOutsideSession": (
        "The new date is not in an exam session. An exam can only be moved within one."
    ),
    "oneOffDate": "A one-off activity moves on its own date.",
    "alreadyMoved": "This occurrence has already been moved.",
    "noOccurrence": "There is no occurrence of this activity on that date.",
    "justMoved": "This occurrence was just moved.",
    "notYourSubject": "You do not teach this subject.",
    "noGroup": "Choose at least one group.",
    "groupNotInSubject": "A group is not taught in this subject.",
    "examDatePast": "The exam date is in the past.",
    "halfHours": "in an exam session a time is on the hour or the half hour",
    "oneHour": "in an exam session the shortest slot is one hour",
    "sessionHours": "in an exam session a slot is between 08:00 and 22:00",
    "notExamSessionDate": "The date is not in an exam session for these groups.",
    "roomOnHoliday": "The room is closed for a holiday on that date.",
    "justScheduled": "This exam was just scheduled.",
    "notLinked": "Your account is not linked to a professor record.",
    "examNotFound": "Exam not found.",
    "notYourExam": "You can only cancel your own exams.",
    "notAnExam": "Only an exam can be cancelled.",
    "examStarted": "Only an exam that has not started yet can be cancelled.",
    "examCancelled": "This exam is already cancelled.",
    "professorBusy": "Professor busy: {name} {start}-{end}.",
    "groupBusy": "Group {group} busy: {name}.",
    "holiday": "Holiday.",
    "examSession": "Exam session.",
    "notExamSession": "Not an exam session.",
}


class Reason(str):
    """The English text, carrying its code and the values put into it."""

    code: str
    params: dict[str, str]

    def __new__(cls, code: str, **params: str) -> "Reason":
        reason = super().__new__(cls, TEXTS[code].format(**params))
        reason.code = code
        reason.params = params
        return reason

    def as_dict(self) -> dict:
        return {"code": self.code, "params": self.params}


class Refused(HTTPException):
    """A refusal the dialogs translate; answered as {detail, reasons} (app/main.py)."""

    def __init__(self, status: int, reason: Reason) -> None:
        super().__init__(status, str(reason))
        self.reason = reason
