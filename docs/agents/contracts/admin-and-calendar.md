# Contracts · Admin and calendar

> Entries of `CONTRACTS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../CONTRACTS.md`](../CONTRACTS.md).

## Provided

### C-008 · Admin users and invitations API (/api/admin/users, /api/admin/invitations)
- **Status:** approved
- **Interface:** HTTP JSON on the backend, same origin, through nginx at `/api/`. Signed in as ADMIN only (403 for any other role, 401 signed out).
- **Consumers:** `frontend/js/pages/admin-users.js` (the Users tab on the admin page, to be built), `frontend/js/api.js`, `frontend/pages/admin/index.html`.
- **Shape:**
  - `GET /api/admin/users?role=ROLE&search=text&limit=1..200 (default 50)&offset=0` → `{items, total, limit, offset}`. `search` is a case-insensitive part of the email; `%` and `_` are plain text. Items: `{id, email, name, role, faculty_name, study_formation_name, created_at}`, by email. A bad role or limit → 422.
  - `PATCH /api/admin/users/{id}/role` with `{role}` (STUDENT, PROFESSOR or STUDENT_ORG) → 200 with the user; the role is kept on later sign-ins. `ADMIN` as the value → 422. An ADMIN user's role → 403. Unknown user → 404.
  - `GET /api/admin/invitations` → `[{id, email, role, token, invite_url, expires_at, created_at}]`: pending and not expired, newest first.
  - `POST /api/admin/invitations` with `{email, role}` (role not ADMIN; the email is stored lower-case) → 201 with the invitation and `invite_url` (`/login?invite=<token>`). An existing account → 409 `{"detail": "User already exists", "existing_user": {"email", "role"}}`. A pending, unexpired invitation for the email → 409. An expired pending one is revoked first.
  - `DELETE /api/admin/invitations/{id}` → 204; marks a pending invitation `revoked`. Not pending → 409; unknown → 404.
- **Rules:** the token is plain text and is shown to the admin only; it is not logged (AGENTS.md). Invitations are described in D-025 and the sign-in side is C-002. Invitations expire 48 hours after creation.
- **Evidence:** backend/app/routers/admin_users.py, backend/app/invitations.py, backend/tests/test_admin_users.py, backend/tests/test_invitation_sign_in.py, backend/alembic/versions/20261125_b7e2d4a9c013_user_invitations.py, backend/alembic/versions/20261125_c4d1e8f2a7b9_user_role_set_by_admin.py
- **Source:** user (plan approved 2026-11-25, answers 1 to 6; created_at and 48-hour expiry 2026-11-25) · code · confidence high
- **Confirmed:** 2026-11-25

### C-012 · Admin data import API (/api/admin/data-import)
- **Status:** approved
- **Interface:** HTTP JSON on the backend, same origin, through nginx at `/api/`. ADMIN only (401 signed out, 403 for any other role).
- **Consumers:** `frontend/js/api.js` (`dataImport`, `startDataImport`); `frontend/js/pages/admin-import.js` (the Data import tab).
- **Shape:**
  - `GET /api/admin/data-import` → `{status, step, started_at, finished_at, source, completed, result}`. `status`: `idle`, `running`, `done`, `failed`. `step`: `faculties`, `planning_units`, `schedules`, `timetable`, `professors`, `clashes` or null. `source`: `panel`, `cli` or null. `completed`: faculty codes already saved. The latest run, whoever started it.
  - `POST /api/admin/data-import`, body optional `{confirm: [faculty codes]}` (those may lose over 10%) → 202 with the same shape; 409 while a run is going, from the panel or a command line.
  - `result` (when done): `schedule` (null if not part of the run): `{inserted, updated, unchanged, restored, cancelled, replaced, kept_edited, unread_entries, not_stored}`; `professors` (or null): `{stored, created, updated, unchanged}`; `problems: [{faculty, kind}]`, `kind`: `planning`, `no_unit`, `download`, `empty`, `load`, `held`, `professors`, `professors_save` (`faculty` null); `held: [{faculty, lost, total}]`; `items: [{source, id, subject, reason}]`; `errors: [text]`; `review: [{faculty, room, day, start, professor, moves}]`; `missing_groups: [name]`; `skipped_professors: [{faculty, id, reason}]`; `failed_professors: [{id, reason}]`; `professor_warnings: [text]`; `email_changes`, `missing_professors`: `[{id, name}]`; `conflicts`: how many wait for review, or null when the timetable was not loaded.
  - `GET /api/admin/data-import/conflicts` → `{items, accepted}`: the conflicts that wait and how many current ones were accepted. An item: `{fingerprint, types, date, weekday, start, end, parity, shared: {room, professor, groups}, faculties, first, second}`; `date` null for a weekly pair; `start`/`end` are the overlap; `types`: `room`, `professor`, `group`; `first`/`second`: `{kind, title, professor, groups, faculty, room, start, end}`, `kind`: `imported`, `added`, `exam`, `booking`.
  - `POST /api/admin/data-import/conflicts/accept` `{fingerprints: [..]}` (at least one) → the same shape. Unknown ones are ignored.
- **Rules:** D-032, D-033. Each run is stored in `import_runs`. A run still marked running with the database lock free shows as `failed`. No email and no database error text is returned, stored or logged.
- **Evidence:** backend/app/routers/admin_data_import.py, backend/app/data_import.py, backend/tests/test_data_import.py, etl/summary.py, backend/app/conflicts.py, backend/tests/test_conflicts.py
- **Source:** user (2026-11-29) · code · confidence high
- **Confirmed:** 2026-12-01

## External

### C-010 · Academic calendar API (/api/academic-periods, /api/admin/academic-periods)
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Interface:** HTTP JSON on the backend, same origin, through nginx at `/api/`.
- **Consumers:** `frontend/js/api.js` (`academicPeriods`, `adminAcademicPeriods`, `createAcademicPeriod`, `updateAcademicPeriod`, `deleteAcademicPeriod`); `frontend/js/pages/admin-calendar.js` (the Academic calendar tab on the admin page); `frontend/js/pages/timetable.js` and `frontend/js/grid.js` (hourly grid, banner, jump); `frontend/js/pages/bookings.js` (hour or module pickers); `frontend/js/modules.js` (the date and week helpers).
- **Shape:**
  - `GET /api/academic-periods` (any signed-in user; 401 signed out) → `[{id, name, type, start_date, end_date, faculty_id, faculty_name}]` ordered by `start_date`. `faculty_id` and `faculty_name` are null for a period of all faculties. `type` is `TEACHING`, `EXAM_SESSION` or `HOLIDAY`; dates are `YYYY-MM-DD`, both inclusive.
  - ADMIN only (403 for any other role, 401 signed out): `GET /api/admin/academic-periods` (same list); `POST` with `{name, type, start_date, end_date, faculty_id}` (`faculty_id` optional, null for all faculties) → 201 with the period; `PUT /{id}` with the same body → 200; `DELETE /{id}` → 204.
  - Errors: 400 when `start_date` is after `end_date`; 409 when the range shares a day with another period of the same faculty, or of all faculties for an all-faculties period (an update ignores itself); 404 for an unknown period or faculty id; 422 for a bad body (unknown type, blank name, name over 150 characters, bad date). Two saves at once are serialised by an advisory lock, so they cannot create an overlap.
- **Rules:** D-028. Names are trimmed. For a faculty and a date: its own period, else the all-faculties period, else `TEACHING` (the helper `get_period_type_for_date`, not this API).
- **Evidence:** backend/app/routers/academic_periods.py, backend/tests/test_academic_periods_api.py, backend/tests/test_academic_calendar_faculty.py
- **Source:** user (spec Task 2, 2026-11-26) · code · confidence high

### C-013 · Calendar export and feed API (/api/calendar/*)
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Interface:** HTTP on the backend, through nginx at `/api/`. Everything needs a signed-in user except the feed, which nginx serves without a session (`location ^~ /api/calendar/feed/` in `infra/nginx/default.conf`) because calendar apps send no cookie.
- **Consumers:** `frontend/js/api.js` (`calendarSemester`, `calendarToken`, `regenerateCalendarToken`); `frontend/js/pages/calendar.js` (the Calendar page, which also opens the download address); calendar apps (Google, Apple, Outlook) for the feed.
- **Shape:**
  - `GET /api/calendar/export.ics?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&include_bookings=true&group_id=UUID&room_id=UUID` → the timetable of the group (default: the user's study formation; for a professor, the classes they teach) or of the room, with both dates included, as `text/calendar; charset=utf-8` and `Content-Disposition: attachment; filename="unispace-timetable.ics"`. Plus the user's own APPROVED bookings unless `include_bookings=false`. One VEVENT per class day, no RRULE; times in Europe/Bucharest; a cancelled class is left out; a moved one has its new day, time and room. 400 for an end before the start, a range of 366 days or more, or no group and no room for a user who is not a professor (a professor with no group or room gets their own classes, or only their bookings when they are not in the ULBS list); 401; 404 for an unknown group or room.
  - `GET /api/calendar/semester` → `{start_date, end_date}` of the user's faculty's planning unit that covers today, both null when none.
  - `GET /api/calendar/ical-token` → `{token, url}`; the token (32 URL-safe characters) is made the first time. `POST /api/calendar/ical-token/regenerate` → a new `{token, url}`; the old one stops working. `url` is `APP_BASE_URL` + `/api/calendar/feed/{token}.ics`.
  - `GET /api/calendar/feed/{token}.ics` → the same file for the token's owner (group timetable, or a professor's own classes, and own bookings) for a rolling window from 7 days ago to 60 days ahead, `Cache-Control: no-cache, must-revalidate`, no attachment header. 404 for an unknown token.
- **Rules:** UIDs are stable so calendar apps update an event instead of duplicating it: `class-{activity id}-{YYYY-MM-DD}@host` and `booking-{booking id}@host`, with the host of `APP_BASE_URL`. A class moved to another day has a new UID for the new day; the old day's event is no longer in the file. Calendar metadata: `VERSION:2.0`, `X-WR-CALNAME:UniSpace Timetable`, `X-WR-TIMEZONE:Europe/Bucharest`. Names, rooms and titles are written as stored (D-012); the field labels in the description (Teacher, Group, Access, Equipment) and the `[Booking]` prefix are English. The feed's only credential is the token (D-040).
- **Change 2026-12-03 (2), user request:** a professor's default timetable is the classes whose `professor_id` is theirs (the same as C-009: every planning unit, one-offs included). Consumer: `frontend/js/pages/calendar.js` (a professor needs no group to download).
- **Evidence:** backend/app/routers/calendar.py, backend/app/ical.py, backend/tests/test_calendar_ical.py, e2e/tests/11-calendar-export.spec.ts, infra/nginx/default.conf
- **Source:** user request (2026-12-03) · confidence high

### C-014 · Announcements API (/api/announcements)
- **Status:** approved
- **Confirmed:** 2026-12-03
- **Interface:** HTTP on the backend, through nginx at `/api/`. Every endpoint needs a signed-in user (401 otherwise).
- **Consumers:** `frontend/js/api.js` (`announcements`, `postAnnouncement`, `deleteAnnouncement`); `frontend/js/pages/announcements.js` (the Announcements page); `frontend/js/pages/timetable.js` (the notice above the grid).
- **Shape:**
  - `GET /api/announcements?kind=&date_from=YYYY-MM-DD&date_to=YYYY-MM-DD&group_id=UUID&limit=50` → the announcements this user may see (D-041), newest first. `limit` 1 to 200 (default 50); `date_from` and `date_to` filter on `event_date` and drop announcements with no date; 422 for a bad `kind`, date or limit. Each item: `{id, kind, title, message, subject_name, groups: [name], event_date, is_automatic, author_name, created_at, can_delete}`. `kind` is `note`, `cancelled`, `room_changed`, `moved` or `exam`.
  - `POST /api/announcements` body `{subject_name, group_ids: [UUID], kind: note|cancelled|room_changed, title (1-150), message (1-2000), event_date}` → 201 with the item. A professor needs `subject_name` to be a subject they teach and every group to take it (400 otherwise; 403 for an account not linked to a professor); an admin may name any existing groups (404 for an unknown one) and any or no subject; 400 for no group; 403 for every other role; 422 for a blank or too long title or message and for the automatic kinds. The students of the groups are emailed once, in Romanian and English.
  - `DELETE /api/announcements/{id}` → 204 for its author or an admin, 403 for anyone else, 404 when it does not exist. Nobody is emailed.
- **Rules:** an announcement informs only: it does not cancel or move anything. There is no edit. `moved` and `exam` announcements are made by the backend when a professor moves a class or schedules an exam (the author is that professor, `is_automatic` is true, the groups are the class's) and send no email of their own. Titles, messages, subject and group names are stored as written (D-012); an automatic message holds both languages.
- **Evidence:** backend/app/routers/announcements.py, backend/app/announcements.py, backend/tests/test_announcements.py, frontend/tests/unit/announcements.test.js, e2e/tests/12-announcements.spec.ts
- **Source:** user request (2026-12-03) · confidence high
