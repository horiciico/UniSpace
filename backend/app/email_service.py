"""Email: one way to send a message, with two backends chosen in config.

`console` logs the text part; `smtp` sends it, with the HTML part as an alternative. Callers queue a
send on the request's BackgroundTasks, so the response does not wait for the server.
A failed send is logged with the subject and the error's type only: never the body,
the address or the password (AGENTS.md). The invite link is a secret: the console shows
`[link hidden]` in its place.

The helpers (invitation, booking approved or rejected, and the priority bump's changes) write each
message in Romanian and English. User-supplied text is escaped in the HTML part.
"""

import html
import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from datetime import date, datetime, time
from email.message import EmailMessage as MailMessage
from email.utils import formataddr
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import BackgroundTasks

from app import config

logger = logging.getLogger(__name__)

# Times in emails are shown in Romanian local time.
LOCAL_TIME = ZoneInfo("Europe/Bucharest")

SMTP_TIMEOUT_SECONDS = 10
HIDDEN_PLACEHOLDER = "[link hidden]"


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str
    html: str | None = None
    # A part of the body that is a secret (an invite link). The console backend never prints it.
    hidden: str | None = None


def queue(background_tasks: BackgroundTasks, message: EmailMessage) -> None:
    """Sends the message after the response is returned."""
    background_tasks.add_task(send, message)


def send_email(
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
    hidden: str | None = None,
) -> None:
    """Sends the message now. Never raises: a failure is logged and the caller carries on."""
    send(EmailMessage(to=to_email, subject=subject, body=text_body, html=html_body, hidden=hidden))


def send(message: EmailMessage) -> None:
    """Sends the message now. Never raises: a failure is logged and the caller carries on."""
    try:
        if config.EMAIL_BACKEND == "smtp":
            _smtp(message)
        else:
            _console(message)
    except Exception as error:
        logger.error(
            "Email '%s' was not sent (%s).",
            message.subject,
            type(error).__name__,
        )


def _console(message: EmailMessage) -> None:
    body = message.body
    if message.hidden:
        body = body.replace(message.hidden, HIDDEN_PLACEHOLDER)
    logger.info("Email (console backend) · %s\n%s", message.subject, body)


def _smtp(message: EmailMessage) -> None:
    mail = MailMessage()
    mail["From"] = formataddr((config.SMTP_FROM_NAME, config.SMTP_FROM_EMAIL))
    mail["To"] = message.to
    mail["Subject"] = " ".join(message.subject.split())  # no line breaks in a header
    mail.set_content(message.body)
    if message.html:
        mail.add_alternative(message.html, subtype="html")
        html_part = mail.get_body(("html",))
        assert html_part is not None  # set just above
        html_part.add_related(
            LOGO_PATH.read_bytes(),
            maintype="image",
            subtype="png",
            cid="<unispace-logo>",
            disposition="inline",
            filename="brand-mark.png",
        )
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=SMTP_TIMEOUT_SECONDS) as server:
        if config.SMTP_USE_TLS:
            server.starttls(context=ssl.create_default_context())
        if config.SMTP_USERNAME:
            server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
        server.send_message(mail)
    logger.info("Email '%s' sent.", message.subject)


# ---- The messages -----------------------------------------------------------

ROLE_NAMES = {
    "STUDENT": ("Student", "Student"),
    "PROFESSOR": ("Profesor", "Professor"),
    "STUDENT_ORG": ("Organizație studențească", "Student organization"),
}
SECTION_BREAK = "\n\n---\n\n"
# The brand mark: attached to every HTML email and shown at the top of it (cid = its reference).
LOGO_PATH = Path(__file__).resolve().parent / "assets" / "brand-mark.png"
LOGO_HTML = (
    '<p><img src="cid:unispace-logo" alt="UniSpace" width="40" height="40" '
    'style="vertical-align:middle"> <strong>UniSpace</strong></p>'
)


@dataclass(frozen=True)
class _Section:
    """One language of a message: an opening sentence, labelled rows, an optional closing sentence
    and an optional link. The text part and the HTML part are both drawn from these fields."""

    intro: str
    rows: list[tuple[str, str]] = field(default_factory=list)
    closing: str | None = None
    link_label: str | None = None
    link: str | None = None


def _render(sections: list[_Section]) -> tuple[str, str]:
    """The text part and the HTML part for the sections (one per language)."""
    texts: list[str] = []
    htmls: list[str] = []
    for section in sections:
        lines = [section.intro]
        lines += [f"{label}: {value}" for label, value in section.rows]
        if section.closing:
            lines.append(section.closing)
        if section.link:
            lines.append(f"{section.link_label}: {section.link}")
        texts.append("\n".join(lines))

        parts = [f"<p>{html.escape(section.intro)}</p>"]
        if section.rows:
            items = "".join(
                f"<li><strong>{html.escape(label)}:</strong> {html.escape(value)}</li>"
                for label, value in section.rows
            )
            parts.append(f"<ul>{items}</ul>")
        if section.closing:
            parts.append(f"<p>{html.escape(section.closing)}</p>")
        if section.link:
            href = html.escape(section.link, quote=True)
            parts.append(f'<p><a href="{href}">{html.escape(section.link_label or "")}</a></p>')
        htmls.append("".join(parts))
    body = "<hr>".join(f"<div>{part}</div>" for part in htmls)
    return SECTION_BREAK.join(texts), f"{LOGO_HTML}{body}"


def _day(day: date) -> str:
    return day.strftime("%d.%m.%Y")


def _span(start: time, end: time) -> str:
    return f"{start.strftime('%H:%M')}–{end.strftime('%H:%M')}"


@dataclass(frozen=True)
class Where:
    """A room and a time, as an email names them."""

    room: str
    day: date
    start: time
    end: time

    def __str__(self) -> str:
        return f"{self.room}, {_day(self.day)}, {_span(self.start, self.end)}"


def send_invitation_email(to_email: str, role: str, invite_url: str, expires_at: datetime) -> None:
    """The invitation to sign in with the invited role. The link is hidden from the console."""
    role_ro, role_en = ROLE_NAMES.get(role, (role, role))
    expires = (
        expires_at.astimezone(LOCAL_TIME).strftime("%d.%m.%Y %H:%M")
        + " (ora României / Romanian time)"
    )
    text, html_body = _render(
        [
            _Section(
                intro=f"Ai fost invitat(ă) în UniSpace cu rolul {role_ro}.",
                closing=(
                    f"Invitația expiră la {expires}. Deschide linkul și autentifică-te "
                    "cu contul Google al acestei adrese de e-mail."
                ),
                link_label="Deschide invitația",
                link=invite_url,
            ),
            _Section(
                intro=f"You have been invited to UniSpace with the role {role_en}.",
                closing=(
                    f"The invitation expires on {expires}. Open the link and sign in "
                    "with the Google account of this email address."
                ),
                link_label="Open the invitation",
                link=invite_url,
            ),
        ]
    )
    send_email(
        to_email,
        "Invitație în UniSpace · Invitation to UniSpace",
        text,
        html_body,
        hidden=invite_url,
    )


def send_booking_approved_email(
    to_email: str,
    room_name: str,
    date: date,
    start_time: time,
    end_time: time,
    title: str,
) -> None:
    text, html_body = _render(
        [
            _Section(
                intro="Cererea ta de rezervare a fost aprobată.",
                rows=[
                    ("Sală", room_name),
                    ("Data", _day(date)),
                    ("Interval", _span(start_time, end_time)),
                    ("Titlu", title),
                ],
            ),
            _Section(
                intro="Your booking request has been approved.",
                rows=[
                    ("Room", room_name),
                    ("Date", _day(date)),
                    ("Time", _span(start_time, end_time)),
                    ("Title", title),
                ],
            ),
        ]
    )
    send_email(to_email, "Rezervare aprobată · Booking approved", text, html_body)


def send_booking_rejected_email(
    to_email: str,
    room_name: str,
    date: date,
    start_time: time,
    end_time: time,
    title: str,
    reason: str | None,
) -> None:
    """The rejection. The admin's reason is given in both languages, only when there is one."""
    ro_rows = [
        ("Sală", room_name),
        ("Data", _day(date)),
        ("Interval", _span(start_time, end_time)),
        ("Titlu", title),
    ]
    en_rows = [
        ("Room", room_name),
        ("Date", _day(date)),
        ("Time", _span(start_time, end_time)),
        ("Title", title),
    ]
    if reason:
        ro_rows.append(("Motiv", reason))
        en_rows.append(("Reason", reason))
    text, html_body = _render(
        [
            _Section(
                intro="Din păcate, cererea ta de rezervare a fost respinsă.",
                rows=ro_rows,
            ),
            _Section(
                intro="Unfortunately, your booking request has been rejected.",
                rows=en_rows,
            ),
        ]
    )
    send_email(to_email, "Rezervare respinsă · Booking rejected", text, html_body)


def _send_change(to_email: str, subject: str, ro: _Section, en: _Section) -> None:
    text, html_body = _render([ro, en])
    send_email(to_email, subject, text, html_body)


def send_relocated_email(
    to_email: str, title: str, old: Where, new: Where, is_booking: bool
) -> None:
    """To the owner of a bumped booking, or the professor of a bumped exam."""
    if is_booking:
        ro_what, en_what = "Rezervarea ta", "Your booking"
        ro_done = (
            "Noua rezervare este deja confirmată. Dacă nu ți se potrivește, o poți anula în "
            "aplicație."
        )
        en_done = (
            "The new booking is already confirmed. If it does not work for you, you can cancel "
            "it in the app."
        )
    else:
        ro_what, en_what = "Examenul tău", "Your exam"
        ro_done = (
            "Noul interval este deja confirmat. Dacă nu ți se potrivește, poți muta examenul "
            "din nou."
        )
        en_done = (
            "The new time is already confirmed. If it does not work for you, you can move the "
            "exam again."
        )
    _send_change(
        to_email,
        "Mutare în UniSpace · Moved in UniSpace",
        _Section(
            intro=(
                f"{ro_what} a primit alt loc, deoarece o activitate cu prioritate mai mare a "
                "fost programată în sală."
            ),
            rows=[("Titlu", title), ("Înainte", str(old)), ("Acum", str(new))],
            closing=ro_done,
        ),
        _Section(
            intro=f"{en_what} was relocated because a higher-priority activity took the room.",
            rows=[("Title", title), ("Before", str(old)), ("Now", str(new))],
            closing=en_done,
        ),
    )


def send_bump_cancelled_email(to_email: str, title: str, where: Where) -> None:
    _send_change(
        to_email,
        "Rezervare anulată · Booking cancelled",
        _Section(
            intro=(
                "Rezervarea ta a fost anulată: o activitate cu prioritate mai mare a ocupat "
                "sala și nu a fost disponibilă nicio altă sală sau alt interval potrivit."
            ),
            rows=[("Titlu", title), ("Rezervarea anulată", str(where))],
        ),
        _Section(
            intro=(
                "Your booking was cancelled: a higher-priority activity took the room and no "
                "other suitable room or time was available."
            ),
            rows=[("Title", title), ("Cancelled booking", str(where))],
        ),
    )


def send_bump_rejected_email(to_email: str, title: str, where: Where) -> None:
    _send_change(
        to_email,
        "Cerere respinsă · Request rejected",
        _Section(
            intro=(
                "Cererea ta de rezervare a fost respinsă automat, deoarece o activitate cu "
                "prioritate mai mare a ocupat intervalul."
            ),
            rows=[("Titlu", title), ("Cererea", str(where))],
        ),
        _Section(
            intro=(
                "Your booking request was rejected automatically because a higher-priority "
                "activity took the slot."
            ),
            rows=[("Title", title), ("Request", str(where))],
        ),
    )


def send_timetable_change_email(to_email: str, subject_name: str, old: Where, new: Where) -> None:
    """To a student of a group whose class or exam was moved."""
    _send_change(
        to_email,
        "Modificare în orar · Timetable change",
        _Section(
            intro="O activitate din orarul tău a fost mutată.",
            rows=[("Activitate", subject_name), ("Înainte", str(old)), ("Acum", str(new))],
        ),
        _Section(
            intro="An activity in your timetable has been moved.",
            rows=[("Activity", subject_name), ("Before", str(old)), ("Now", str(new))],
        ),
    )


ANNOUNCEMENT_KINDS = {
    "note": ("Anunț", "Announcement"),
    "cancelled": ("Anulat", "Cancelled"),
    "room_changed": ("Sală schimbată", "Room changed"),
}


def send_announcement_email(
    to_email: str,
    subject_name: str | None,
    title: str,
    message: str,
    kind: str,
    event_date: date | None,
    author: str,
) -> None:
    """To a student of a group an announcement is for. The title and message are written by the
    author and are shown as written (D-012)."""
    ro_kind, en_kind = ANNOUNCEMENT_KINDS.get(kind, ANNOUNCEMENT_KINDS["note"])

    def rows(label_kind: str, subject: str, day: str, by: str) -> list[tuple[str, str]]:
        result = [(label_kind, title)]
        if subject_name:
            result.append((subject, subject_name))
        if event_date:
            result.append((day, _day(event_date)))
        return [*result, (by, author)]

    _send_change(
        to_email,
        f"{title} · {ro_kind} / {en_kind}",
        _Section(
            intro="Ai un anunț nou în UniSpace.",
            rows=rows(ro_kind, "Disciplină", "Data", "De la"),
            closing=message,
        ),
        _Section(
            intro="You have a new announcement in UniSpace.",
            rows=rows(en_kind, "Subject", "Date", "From"),
            closing=message,
        ),
    )


def send_booking_cancelled_email(
    to_email: str, title: str, where: Where, was_approved: bool
) -> None:
    """To the owner, confirming what they cancelled."""
    ro_what = "rezervarea" if was_approved else "cererea de rezervare"
    en_what = "booking" if was_approved else "booking request"
    _send_change(
        to_email,
        "Anulare confirmată · Cancellation confirmed",
        _Section(
            intro=f"Ai anulat {ro_what}.",
            rows=[("Titlu", title), ("Anulat", str(where))],
        ),
        _Section(
            intro=f"You cancelled your {en_what}.",
            rows=[("Title", title), ("Cancelled", str(where))],
        ),
    )


def send_exam_cancelled_email(to_email: str, subject_name: str, where: Where) -> None:
    """To a student of a group whose exam was cancelled."""
    _send_change(
        to_email,
        "Examen anulat · Exam cancelled",
        _Section(
            intro="Un examen din orarul tău a fost anulat.",
            rows=[("Examen", subject_name), ("Era programat", str(where))],
        ),
        _Section(
            intro="An exam in your timetable has been cancelled.",
            rows=[("Exam", subject_name), ("Was scheduled", str(where))],
        ),
    )
