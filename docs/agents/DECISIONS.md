# Decisions — UniSpace

<!-- graffino-agentic:begin v1 -->
> Constraints the code must obey. Status: `approved` (obey) · `proposed` (do not
> build on it) · `superseded-by <ID>` (kept to explain old code).
> Adding or changing an entry needs the user's OK (AGENTS.md → The gate).
<!-- graffino-agentic:end -->

## Index
### [Auth and users](decisions/auth-and-users.md)
- D-009 · Login is a signed HttpOnly session cookie, 8 hours
- D-010 · Pages are gated by nginx, not by JavaScript
- D-019 · One email is one professor; the stored id is kept when the API changes it
- D-020 · Role on every sign-in: professor list, then university address, otherwise rejected
- D-021 · The admin signs in with one .env credential pair; the session is the same as Google's
- D-022 · A student chooses a faculty and a study formation on first sign-in
- D-025 · Admins invite users by email; an invitation admits a new account; admin-set roles persist

### [Features](decisions/features.md)
- D-040 · The calendar feed is public and protected by a personal secret token in its address
- D-041 · Who sees an announcement is decided in one backend query, from its groups and its subject

### [Interface](decisions/interface.md)
- D-011 · The interface is in Romanian and English, from one dictionary per language
- D-012 · Records from the backend are shown as they arrive, not translated in the frontend

### [Platform](decisions/platform.md)
- D-001 · Backend is Python 3.12 with FastAPI
- D-002 · Database is PostgreSQL; schema changes go through Alembic migrations
- D-003 · Frontend is plain HTML, CSS and JavaScript
- D-004 · The local stack runs in Docker Compose
- D-005 · Configuration comes from the environment; .env is never committed
- D-006 · Primary keys are UUIDs; enums are native PostgreSQL enums
- D-008 · day_of_week is an integer 1 to 7, Monday = 1
- D-018 · Frontend unit tests use Vitest and jsdom, as dev-only tools; the app stays plain files
- D-038 · End-to-end tests use Playwright, on the host, with their own Compose stack

### [Rooms and calendar](decisions/rooms-and-calendar.md)
- D-017 · Admin off-limits marks are stored in an off_limits table
- D-023 · Any signed-in user can request a room; an admin's booking is approved at once
- D-024 · Admin-managed room fields are never written by the classroom ETL
- D-026 · A professor moves one teaching occurrence; it takes effect at once and blocks on conflicts
- D-028 · Each faculty has its own academic calendar, with all-faculties periods as the default
- D-029 · A class cannot be moved onto a holiday or into an exam session, and an approval follows the calendar
- D-030 · Exams are scheduled in half hours, only in the groups' exam session
- D-035 · Five priority levels; a booking stores the level of its owner's role
- D-036 · Room requirements are stored on bookings and activities; what a replacement room needs
- D-037 · The bump is planned as an all-or-nothing dry run, in a fixed search order

### [Schedule and import](decisions/schedule-and-import.md)
- D-014 · Parity is by week number: 0 ALL, 1 ODD, 2 EVEN
- D-015 · Imported activities are bound to a planning unit; the ETL skips manually modified rows
- D-016 · One-off changes are exceptions; permanent changes go through an admin request
- D-032 · An import never deletes, keeps a different class apart, and holds back large losses
- D-033 · Overlaps are listed for an admin to accept, never changed
- D-034 · An imported class is named by its subject
- D-039 · ULBS's timetable for a group decides which classes it also attends

---
