# Decisions · Features

> Entries of `DECISIONS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../DECISIONS.md`](../DECISIONS.md).

## D-040 · The calendar feed is public and protected by a personal secret token in its address
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-12-03
- **Rule:** The live calendar feed (`GET /api/calendar/feed/{token}.ics`, C-013) needs no session: its only credential is the user's `users.ical_token` (nullable, unique, 32 URL-safe random characters, made on first use). A wrong token is a 404. A user can replace it at any time, which stops the old address at once. The feed shows the user's group timetable (a professor's own classes) and own approved bookings from 7 days ago to 60 days ahead. Anyone who has the address can read them: the page says not to share it.
- **Why:** Google, Apple and Outlook calendars fetch the address on their own and cannot send a cookie or a header. A secret in the address is the usual way to give them access to one person's data.
- **Accepted risk:** the token is in the request address, so it appears in the access logs of nginx, Caddy and uvicorn and in a browser's history. It is not masked there. It does not give access to anything but that user's timetable and bookings.
- **Rejected:** a login for calendar apps (they cannot do it); a feed per group with no secret (it would also have to carry each student's bookings); a link that expires (a subscription would stop working).
- **Evidence:** backend/app/routers/calendar.py, backend/app/models/user.py, backend/alembic/versions/20261203_f2b9d4c7a601_user_ical_token.py, infra/nginx/default.conf, backend/tests/test_calendar_ical.py
- **Source:** user (2026-12-03) · confidence high

## D-041 · Who sees an announcement is decided in one backend query, from its groups and its subject
- **Status:** approved
- **Confirmed:** 2026-12-03
- **Date:** 2026-12-03
- **Rule:** An announcement (C-014) is for one or more student groups (`announcement_groups`) and optionally one subject (`subject_name`, matched by name as in D-034). It is visible to: a student whose `study_formation_id` is one of its groups; a professor who teaches that subject (their `professor_subjects`) or who wrote it; an admin, all. A student organization, and a student with no study formation, see none. The rule lives only in `visible_condition` in `backend/app/announcements.py`; the frontend never filters for visibility. Professors post for a subject they teach and a subset of its groups, admins to any groups. Posting emails the students of the groups once; deleting emails nobody; an automatic `moved` or `exam` announcement sends no email.
- **Why:** The user wants every user to see only what concerns them, and a moved class or a scheduled exam to be announced on its own to the groups affected (2026-12-03).
- **Rejected:** filtering in the page (a student could read the API); a per-user inbox table (a row for each student and announcement for no gain); emailing for automatic announcements (the move already emails its students).
- **Evidence:** backend/app/announcements.py, backend/alembic/versions/20261203_a8c3e5f1d742_announcements.py, backend/tests/test_announcements.py
- **Source:** user (2026-12-03) · confidence high
