# Decisions — UniSpace

<!-- graffino-agentic:begin v1 -->
> Constraints the code must obey. Status: `approved` (obey) · `proposed` (do not
> build on it) · `superseded-by <ID>` (kept to explain old code).
> Adding or changing an entry needs the user's OK (AGENTS.md → The gate).
<!-- graffino-agentic:end -->

## Index
- D-001 · Backend is Python 3.12 with FastAPI
- D-002 · Database is PostgreSQL; schema changes go through Alembic migrations
- D-003 · Frontend is plain HTML, CSS and JavaScript
- D-004 · The local stack runs in Docker Compose
- D-005 · Configuration comes from the environment; .env is never committed
- D-006 · Primary keys are UUIDs; enums are native PostgreSQL enums
- D-008 · day_of_week is an integer 1 to 7, Monday = 1
- D-009 · Login is a signed HttpOnly session cookie, 8 hours
- D-010 · Pages are gated by nginx, not by JavaScript
- D-011 · The interface is in Romanian and English, from one dictionary per language
- D-012 · Records from the backend are shown as they arrive, not translated in the frontend
- D-014 · Parity is by week number: 0 ALL, 1 ODD, 2 EVEN
- D-015 · Imported activities are bound to a planning unit; the ETL skips manually modified rows
- D-016 · One-off changes are exceptions; permanent changes go through an admin request
- D-017 · Admin off-limits marks are stored in an off_limits table
- D-018 · Frontend unit tests use Vitest and jsdom, as dev-only tools; the app stays plain files
- D-019 · One email is one professor; the stored id is kept when the API changes it
- D-020 · Role on every sign-in: professor list, then university address, otherwise rejected
- D-021 · The admin signs in with one .env credential pair; the session is the same as Google's
- D-022 · A student chooses a faculty and a study formation on first sign-in
- D-023 · Any signed-in user can request a room; an admin's booking is approved at once
- D-024 · Admin-managed room fields are never written by the classroom ETL
- D-025 · Admins invite users by email; an invitation admits a new account; admin-set roles persist
- D-026 · A professor moves one teaching occurrence; it takes effect at once and blocks on conflicts
- D-028 · Each faculty has its own academic calendar, with all-faculties periods as the default
- D-029 · A class cannot be moved onto a holiday or into an exam session, and an approval follows the calendar
- D-030 · Exams are scheduled in half hours, only in the groups' exam session
- D-032 · An import never deletes, keeps a different class apart, and holds back large losses
- D-033 · Overlaps are listed for an admin to accept, never changed
- D-034 · An imported class is named by its subject
- D-035 · Five priority levels; a booking stores the level of its owner's role
- D-036 · Room requirements are stored on bookings and activities; what a replacement room needs
- D-037 · The bump is planned as an all-or-nothing dry run, in a fixed search order
- D-038 · End-to-end tests use Playwright, on the host, with their own Compose stack
- D-039 · ULBS's timetable for a group decides which classes it also attends
- D-040 · The calendar feed is public and protected by a personal secret token in its address
- D-041 · Who sees an announcement is decided in one backend query, from its groups and its subject

---

## D-001 · Backend is Python 3.12 with FastAPI
- **Status:** approved
- **Date:** 2026-11-11
- **Rule:** The backend is a FastAPI application in `backend/app/`. HTTP endpoints are FastAPI routes.
- **Why:** The user chose Python with FastAPI for the backend.
- **Rejected:** none stated
- **Evidence:** backend/app/main.py:5, backend/requirements.txt
- **Source:** user · confidence high
- **Confirmed:** 2026-11-12

## D-002 · Database is PostgreSQL; schema changes go through Alembic migrations
- **Status:** approved
- **Date:** 2026-11-11
- **Rule:** The database is PostgreSQL. Every schema change is an Alembic revision in `backend/alembic/versions/`. The app never creates tables at runtime.
- **Why:** The user chose PostgreSQL with Alembic. Revisions keep schema changes reviewable and reproducible.
- **Rejected:** none stated
- **Evidence:** backend/alembic.ini, backend/alembic/env.py, backend/app/db.py:9
- **Source:** user · confidence high
- **Confirmed:** 2026-11-26

## D-003 · Frontend is plain HTML, CSS and JavaScript
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-11-11
- **Rule:** The frontend is static HTML, CSS and JS in `frontend/`, served by nginx.
- **Why:** The user chose the usual HTML, CSS and JS for the frontend.
- **Rejected:** none stated
- **Evidence:** frontend/pages/shared/index.html, docker-compose.yml (service `frontend`)
- **Source:** user · confidence medium
- **Owner note:** The user named no framework or bundler, so this entry assumes none. Confirm, or name the tool to add.

## D-004 · The local stack runs in Docker Compose
- **Status:** approved
- **Date:** 2026-11-11
- **Rule:** The database, backend and frontend run as containers defined in `docker-compose.yml`. The backend image is built from `backend/Dockerfile`.
- **Why:** The user asked for containerization with Docker Compose.
- **Rejected:** none stated
- **Evidence:** docker-compose.yml, backend/Dockerfile
- **Source:** user · confidence high
- **Confirmed:** 2026-11-12

## D-005 · Configuration comes from the environment; .env is never committed
- **Status:** approved
- **Date:** 2026-11-11
- **Rule:** Settings are read from environment variables. `DATABASE_URL` is read in `backend/app/config.py`. Local values and secrets live in `.env`, which git ignores. `.env.example` lists the names.
- **Why:** Credentials must stay out of the repository. Compose reads them from `.env`.
- **Rejected:** none stated
- **Evidence:** backend/app/config.py:4, docker-compose.yml (env_file), .env.example, .gitignore
- **Source:** code · confidence high
- **Confirmed:** 2026-11-12

## D-006 · Primary keys are UUIDs; enums are native PostgreSQL enums
- **Status:** approved
- **Date:** 2026-11-12
- **Rule:** Every table has a `uuid` primary key defaulting to `gen_random_uuid()`. Enumerated columns use native PG enum types (SQLAlchemy `Enum`).
- **Why:** The user chose UUIDs so imported and booked rows cannot collide on ids.
- **Rejected:** integer keys
- **Evidence:** backend/app/models/*.py, backend/alembic/versions/20261111_84fcf3042b4d_scheduling_schema.py
- **Source:** user · confidence high
- **Confirmed:** 2026-11-26

## D-008 · day_of_week is an integer 1 to 7, Monday = 1
- **Status:** approved
- **Date:** 2026-11-12
- **Rule:** `activity.day_of_week` is a SmallInteger 1-7 (ISO, Monday = 1), enforced by a CHECK. Python's `date.weekday()` is 0-6, so use `isoweekday()`.
- **Why:** The user asked for a simple integer 1-7.
- **Rejected:** 0-6, a DB enum
- **Evidence:** backend/app/models/activity.py
- **Source:** user · confidence high
- **Confirmed:** 2026-11-12

## D-009 · Login is a signed HttpOnly session cookie, 8 hours
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-11-16
- **Rule:** Sign-in sets Starlette's signed session cookie (`SessionMiddleware`): HttpOnly, SameSite=Lax, 8-hour lifetime, Secure when `COOKIE_SECURE=true`. No JWT for now. The cookie holds `user_id` only.
- **Why:** Authlib needs the session cookie for the OAuth state anyway; one mechanism, no extra library. The user said a separate JWT is "not yet".
- **Rejected:** a separate JWT cookie (for now)
- **Evidence:** backend/app/main.py, backend/app/auth.py:start_session
- **Source:** user (cookie flags, lifetime proposed by the agent) · confidence medium

## D-010 · Pages are gated by nginx, not by JavaScript
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-11-16
- **Rule:** nginx serves a frontend page only after `auth_request` to the backend (`/auth/me`; `/auth/admin` for `/admin/`) succeeds. Signed out goes to `/login`; a non-admin on `/admin/` goes to `/`. Public: `/login`, `/styles/`, `/components/`, `/js/`, `/i18n/`, `/health`, `/auth/`. Client scripts never decide access.
- **Why:** The static files are public on the server, so a script gate is only cosmetic. The user wants the app reachable only when signed in, also by typing a URL.
- **Rejected:** a JavaScript-only gate (the old localStorage dummy)
- **Evidence:** infra/nginx/default.conf, frontend/js/auth.js
- **Source:** user · confidence high

## D-011 · The interface is in Romanian and English, from one dictionary per language
- **Status:** approved
- **Date:** 2026-11-17
- **Rule:** Every text the frontend shows is in `frontend/i18n/ro.js` and `frontend/i18n/en.js` under the same key, used through `data-i18n`, `data-i18n-attr` or `UniSpaceI18n.t()`. The first visit uses the browser language if it lists Romanian or English (the first of them listed), otherwise Romanian. A choice made with the RO | EN toggle is kept in `localStorage` (`unispace-lang`) and wins over the browser. Switching does not reload the page.
- **Why:** The users are Romanian and the brief is in Romanian, and English is needed too. Keys in one place keep both languages complete.
- **Rejected:** a translation library (a dependency with no need yet); JSON fetched at run time; a reload on switch
- **Evidence:** frontend/i18n/i18n.js, frontend/i18n/ro.js, frontend/i18n/en.js, frontend/components/app.js, frontend/components/header.js, backend/tests/test_i18n.py
- **Source:** user · confidence high
- **Confirmed:** 2026-12-01

## D-012 · Records from the backend are shown as they arrive, not translated in the frontend
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-11-17
- **Rule:** Courses, rooms, teachers, times of real classes and other records that come from the backend are displayed as received. They are not put in the dictionaries. Labels the frontend defines (headings, buttons, fields, notices, status words such as Free or Cancelled, weekday names, role names) are translated. Sample rows in the placeholder pages are data and stay as they are. One exception (user, 2026-12-03): on the room description under a room's timetable, the notes "Mereu deschisă", "Cheia la portar" and "N PC-uri" (the phrases the room seeding script writes) are translated; any other note is shown as written.
- **Why:** The user decided this: the data changes with the backend, so a copy in the frontend would go stale.
- **Rejected:** translating course and room names in the frontend
- **Evidence:** frontend/pages/student/timetable.html, frontend/js/pages/timetable.js, frontend/pages/shared/index.html (sample cards)
- **Source:** user · confidence high

## D-014 · Parity is by week number: 0 ALL, 1 ODD, 2 EVEN
- **Status:** approved
- **Date:** 2026-11-19
- **Rule:** A recurring activity runs in every week (`ALL`, API value 0), only in odd-numbered weeks (`ODD`, API value 1), or only in even-numbered weeks (`EVEN`, API value 2). Week 1 is the first week of the academic year, so it is odd. The ETL maps the API integer to the `Parity` enum (`ALL`, `ODD`, `EVEN`).
- **Why:** Courses run every second week. The user defined the mapping.
- **Rejected:** none stated
- **Evidence:** backend/app/models/enums.py:Parity, docs/agents/OPEN-QUESTIONS.md (Q-013)
- **Source:** user · confidence high
- **Confirmed:** 2026-11-19

## D-015 · Imported activities are bound to a planning unit; the ETL skips manually modified rows
- **Status:** approved
- **Date:** 2026-11-19
- **Rule:** Each imported activity links to its planning time unit (`planning_time_unit_id`) and has an `external_id` that is unique within that unit. The ETL updates rows with `is_manually_modified = false` and skips rows with `is_manually_modified = true`. Student bookings are not activities: they live in the `bookings` table, which has no `external_id` and no planning unit (step 1 of the room booking feature).
- **Why:** The ETL can re-run without duplicates, and admin edits are not overwritten.
- **Rejected:** none stated
- **Evidence:** backend/app/models/activity.py (planned columns), docs/agents/OPEN-QUESTIONS.md (Q-013)
- **Source:** user · confidence high
- **Confirmed:** 2026-11-24

## D-016 · One-off changes are exceptions; permanent changes go through an admin request
- **Status:** approved
- **Date:** 2026-11-19
- **Rule:** A professor can move or cancel one occurrence of a course. That is an `activity_exceptions` row (renamed from `event_exceptions`). A permanent change is a `rule_change_requests` row; an admin reviews it and applies it, which sets `is_manually_modified = true` on the activity.
- **Why:** The user decided professors change single occurrences themselves, and permanent changes need an admin.
- **Rejected:** none stated
- **Evidence:** docs/agents/OPEN-QUESTIONS.md (Q-012)
- **Source:** user · confidence high
- **Confirmed:** 2026-11-19

## D-017 · Admin off-limits marks are stored in an off_limits table
- **Status:** approved
- **Date:** 2026-11-19
- **Rule:** An admin can mark one or more days as off limits, for the whole period or a set period. An admin can mark a room as off limits for one or more days, or for a time window within a day. These marks live in an `off_limits` table. The scope of a day mark (whole university or one faculty) is open in Q-014.
- **Why:** The user described these rules. A table keeps the marks separate from the imported schedule.
- **Rejected:** none stated
- **Evidence:** docs/agents/OPEN-QUESTIONS.md (Q-010, Q-014)
- **Source:** user · confidence high
- **Confirmed:** 2026-11-19

## D-018 · Frontend unit tests use Vitest and jsdom, as dev-only tools; the app stays plain files
- **Status:** approved
- **Date:** 2026-11-23
- **Rule:** The frontend stays plain HTML, CSS and JavaScript with no framework and no bundler (D-003). Its unit tests use Vitest (the test runner of the Vite family) with jsdom. Both are devDependencies in `frontend/package.json`, run only in the `frontend-test` compose service (profile `test`), and are never loaded by a page. nginx serves the same files as before.
- **Why:** The user asked for unit tests with full coverage of the browser scripts, using Vite. Vitest is Vite's own test runner, so no bundler is added to the app.
- **Rejected:** a bundler or framework for the app; a browser-only test run without a DOM library.
- **Evidence:** frontend/package.json, frontend/vitest.config.js, frontend/tests/, docker-compose.yml (service `frontend-test`), docs/agents/ARCHITECTURE.md (Unit tests)
- **Source:** user · confidence high
- **Confirmed:** 2026-11-23

## D-019 · One email is one professor; the stored id is kept when the API changes it
- **Status:** approved
- **Date:** 2026-11-23
- **Rule:** A professor is identified by the normalized email (stripped, lower-case). Records that share an email are one professor. The kept id is the id already stored for that email, else an id used by an activity, else the smallest id. Each other id is left out and logged as a warning. If the API drops the stored id and gives the same email a new id, the stored row takes the new id, and the users and activities that pointed at the old id are moved to the new one. This happens on full runs only (all faculties, every file readable); a partial run reports the refusal instead.
- **Why:** The ULBS system holds duplicate records for one person. `professors.email` must stay unique, and login matches on it, so one person cannot have two rows.
- **Rejected:** storing both ids (the email must be unique); deleting the stored row when the id changes (the professors pipeline never deletes rows).
- **Evidence:** etl/professors/load.py (merge_records, plan_rekeys, rekey_professor), docs/agents/OPEN-QUESTIONS.md (Q-016), etl/professors/tests/
- **Source:** user (answered Q-016 and approved this decision, 2026-11-23) · confidence high
- **Confirmed:** 2026-11-23

## D-020 · Role on every sign-in: professor list, then university address, otherwise rejected
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-11-23
- **Rule:** On every Google sign-in the email is normalized (stripped, lower-case) and the role is resolved in this order:
  1. the email is in `professors` → PROFESSOR, on any domain; `users.professor_id` is set to the professor's id;
  2. `is_student_association(email)` is true → STUDENT_ORG (a placeholder hook that returns False until student associations are identified);
  3. the email ends with `@ulbsibiu.ro` and the Google `hd` claim agrees → STUDENT; a former professor who is no longer in `professors` goes back to STUDENT;
  4. anything else → 403. This includes a former professor who signs in from an external address.
  A login never lowers an existing ADMIN or STUDENT_ORG. Invitations are no longer used for sign-in (the old `invitations` table was dropped on 2026-12-01).
- **Why:** The user decided this on 2026-11-23. Registered professors may sign in from any address; university addresses are students; everyone else is kept out.
- **Rejected:** invitations for external accounts (the professor list replaces them); lowercase role names (the enum values are used).
- **Superseded in part by:** D-025 (a valid invitation admits a new account; a role set by an admin is kept on sign-in).
- **Evidence:** backend/app/auth.py (resolve_user, decide_role, is_student_association), backend/tests/test_auth.py, docs/agents/CONTRACTS.md (C-002)
- **Source:** user (answers 1-4 and the proposal, 2026-11-23) · confidence high

## D-021 · The admin signs in with one .env credential pair; the session is the same as Google's
- **Status:** approved
- **Date:** 2026-11-23
- **Rule:** `POST /auth/admin-login` takes `username` and `password` and compares both with `ADMIN_USERNAME` and `ADMIN_PASSWORD` from `.env` using `secrets.compare_digest`. The values are plain text in `.env` for now. If either is empty, the admin login is off and always answers 401. On success the backend creates or updates the `users` row whose email is `ADMIN_USERNAME` (lower-case), with role ADMIN, and issues the usual session cookie (D-009). A wrong username or password answers 401 with the same message. The route is under `/auth/`, outside the `/api/` gate.
- **Why:** The admin needs a sign-in that does not use Google. The user chose a plain-text password in `.env` for now; a stored hash is a possible later change (it would be a PROPOSAL).
- **Rejected:** credentials hard-coded in the source (AGENTS.md forbids secrets in files); `/api/auth/admin-login` (nginx would refuse it to a signed-out admin); a role field in the session cookie (changes D-009).
- **Evidence:** backend/app/routers/auth.py (admin_login), backend/app/config.py, .env.example, infra/nginx/default.conf (`location /auth/`)
- **Source:** user (chose option a and plain text, 2026-11-23) · confidence high
- **Confirmed:** 2026-11-23

## D-022 · A student chooses a faculty and a study formation on first sign-in
- **Status:** approved
- **Date:** 2026-11-23
- **Rule:** On sign-in, a STUDENT whose `users.faculty_id` is empty is asked for a faculty, then for one of that faculty's study formations, in a dialog that cannot be closed. Both are saved on the user row: `faculty_id` (FK to `faculties`) and `study_formation_id` (FK to `student_groups`, ON DELETE SET NULL). Both are nullable and filled only for students. The formation must be one of the faculty's formations (the list of `GET /api/groups?faculty_id=`). Other roles are not asked.
- **Why:** The ULBS data gives no student emails, so a course change cannot be sent to students directly. The faculty and formation on record are what the warnings will be based on. (user request, 2026-11-23)
- **Rejected:** a single column for the formation only (a formation can appear under more than one faculty in the data, so the faculty would be a guess); a dialog the student can skip; a new `student_groups.faculty_id` column (a schema and loader change for a list the existing lookup already gives).
- **Evidence:** backend/alembic/versions/20261123_b0f9c8035187_user_study_profile_faculty_and_formation.py, backend/app/models/user.py (needs_onboarding), backend/app/routers/study_profile.py, backend/app/routers/lookups.py (faculty_groups), frontend/components/onboarding.js
- **Source:** user (request and answers, 2026-11-23) · confidence high
- **Confirmed:** 2026-11-26

## D-023 · Any signed-in user can request a room; an admin's booking is approved at once
- **Status:** approved
- **Date:** 2026-11-24
- **Rule:** Any signed-in role (student, student organization, professor, admin) can request a room booking. A request by an ADMIN is `approved` at once. Any other role's request is `pending` until an admin approves it. Only `approved` bookings block a room; `pending` ones do not.
- **Why:** The user decided that every role books through the same flow, and that an admin's booking needs no second approval.
- **Rejected:** only students and student organizations can book (the earlier default, replaced by the user's decision)
- **Evidence:** backend/app/routers/bookings.py (create_booking), backend/tests/test_bookings_api.py
- **Source:** user · confidence high
- **Confirmed:** 2026-12-01

## D-024 · Admin-managed room fields are never written by the classroom ETL
- **Status:** approved
- **Date:** 2026-11-24
- **Rule:** The classroom loader (`upsert_classroom`) writes only `name`, `capacity` and `faculty_id` of a room. It never writes `is_bookable`, `has_projector`, `board_types`, `access_notes` or `equipment_notes`. An admin sets those through `/api/admin/classrooms` (C-007), and a rerun of the import keeps them.
- **Why:** An admin's edit must survive the next import of the schedule.
- **Rejected:** none stated
- **Evidence:** etl/schedule/loader.py (upsert_classroom), etl/schedule/tests/test_loader_db.py (test_a_rerun_keeps_the_admin_room_fields_and_updates_only_the_etl_fields), backend/app/routers/classroom_attributes.py
- **Source:** user (approved proposal P1, 2026-11-24) · code · confidence high
- **Confirmed:** 2026-11-24

## D-025 · Admins invite users by email; an invitation admits a new account; admin-set roles persist
- **Status:** approved
- **Date:** 2026-11-25
- **Rule:** An admin invites an email with a non-admin role (STUDENT, PROFESSOR, STUDENT_ORG; never ADMIN) through `user_invitations`. An invitation is pending until used, expires 48 hours after it is created, and is revoked if the admin revokes it. When an admin creates an invitation, only an expired pending invitation for the same email is revoked first; an unexpired pending invitation for that email still gives 409. At most one pending invitation per email. The invite link is `/login?invite=<token>`. The login page passes the token to `/auth/login`, which keeps it in the session; the Google callback consumes it. On a new account (no user row with that email or Google id), a pending, unexpired invitation whose token and email match the sign-in gives the invitation's role, after the professor list and before the `@ulbsibiu.ro` and 403 rules. The invitation becomes `accepted`. A role an admin sets (on the Users tab or through an invitation) is kept on every later sign-in, from any address, and a sign-in does not overwrite it (`users.role_set_by_admin`). An account whose role was set this way is not refused for its address. The invitation token is stored in plain text, so an admin can copy the link again: an accepted trade-off.
- **Why:** The user needs a way to add student organization representatives and other users outside the professor list. Admin-set roles must survive the next sign-in (D-020 would otherwise reset them). The user decided this on 2026-11-25, with the answers below the plan.
- **Rejected:** a new registration page with a password (Q-007: Google only); an invitation admitting an existing account (only new accounts); overwriting an admin-set role on sign-in.
- **Evidence:** backend/app/auth.py (resolve_user, decide_role), backend/app/invitations.py, backend/app/models/user_invitation.py, backend/alembic/versions/20261125_b7e2d4a9c013_user_invitations.py, backend/alembic/versions/20261125_c4d1e8f2a7b9_user_role_set_by_admin.py, backend/alembic/versions/20261125_d5a9f0c3b8e1_invitation_expiry_48_hours.py, backend/alembic/versions/20261125_e6b0a1d4c9f2_users_created_at.py, backend/tests/test_user_invitations.py, backend/tests/test_invitation_sign_in.py, backend/tests/test_admin_users.py
- **Source:** user (plan answers 1 to 6, 2026-11-25; wording tweaks 2026-11-25) · confidence high
- **Confirmed:** 2026-11-25

## D-026 · A professor moves one teaching occurrence; it takes effect at once and blocks on conflicts
- **Status:** approved
- **Date:** 2026-11-26
- **Rule:** A PROFESSOR linked to a `professors` row (LOWER(users.email) = LOWER(professors.email)) may move one occurrence of an activity they teach:
  1. The move takes effect at once (no admin approval). It is an `activity_exceptions` row for that occurrence (D-016).
  2. Only one occurrence (one date) moves. Permanent, semester-wide changes stay out of scope (D-016: an admin request).
  3. There is no cancel action for a class (a professor can cancel an exam, D-037; amended 2026-12-01). A moved occurrence is the new source of truth; moving it again uses the same flow on the moved occurrence.
  4. A move is allowed only to a slot where every target group and the professor are free, and where a bookable classroom is free (the availability rules of C-009).
  5. The vacated occurrence is freed at once: its classroom and time become bookable and free in the availability and free-room checks across the app (Q-017).
  6. A PROFESSOR user with no matching `professors` row has no activities and cannot move any; the app shows an empty state.
- **Why:** The user approved these rules for the professor reschedule flow (PR 1), which is also the base of Schedule Exam (PR 2). Single occurrences keep the schedule correct for one week without a permanent change.
- **Rejected:** a cancel action (a move replaces it); a permanent change from the professor's own screen (admin request, D-016); a move that needs admin approval.
- **Evidence:** backend/app/professors.py (get_professor_for_user), backend/app/routers/professors.py, backend/app/availability.py, backend/app/planning.py (occurrences), backend/tests/test_professor_timetable.py, backend/tests/test_professor_availability.py. Rules 1 to 6 are enforced by the move endpoint (C-009, backend/app/moves.py, backend/tests/test_professor_move.py). The frontend Move Activity modal is not built yet.
- **Source:** user (business rules 1 to 6, pasted spec "Business Rules (Approved)", 2026-11-26) · confidence high
- **Amended 2026-12-01, approved by the user:** rule 4 no longer holds as written. D-037 applies: lower levels can be moved out of the room, and a professor's own classes do not block their class move.
- **Confirmed:** 2026-12-01

## D-028 · Each faculty has its own academic calendar, with all-faculties periods as the default
- **Status:** approved
- **Date:** 2026-11-26
- **Rule:** An `academic_periods` row belongs to one faculty (`faculty_id`) or to all faculties (`faculty_id` NULL). Periods are set by an admin, `start_date`..`end_date` inclusive, with no overlaps within the same faculty or within the all-faculties rows. For a faculty and a date the type is: the faculty's own covering period, else the all-faculties covering period, else `TEACHING`.
  - `TEACHING`: the 90-minute module grid; weekly recurring courses are active.
  - `EXAM_SESSION`: half-hour steps 08:00 to 22:00, minimum 1 hour (D-030, changed 2026-11-27 from whole hours); weekly recurring courses are suppressed.
  - `HOLIDAY`: weekly recurring courses are suppressed; new bookings are disabled.
  Which faculty counts: a weekly course follows the faculty of its planning unit; a room booking follows the room's faculty (a campus room follows the all-faculties periods); the timetable follows the room's faculty in the room view and the selected faculty in the group and professor views; in "Orarul meu" each course follows its own faculty, the banner names the affected faculties, and the grid is hourly when any of them is in an exam session. Overlap is enforced by the application helper; the database only checks `start_date <= end_date`.
- **Why:** The faculties do not have the same year structure (user, 2026-11-26).
- **Rejected:** per-faculty periods only (a shared holiday would be entered once per faculty and campus rooms would have no calendar); the booker's faculty for room bookings (one room would have different times per person); all-faculties-only banner and grid in "Orarul meu"; a database exclusion constraint.
- **Evidence:** backend/app/academic_calendar.py, backend/app/planning.py, backend/app/routers/academic_periods.py, backend/tests/test_academic_calendar_faculty.py
- **Source:** user (request, answers and plan approval, 2026-11-26) · confidence high
- **Confirmed:** 2026-11-26

## D-029 · A class cannot be moved onto a holiday or into an exam session, and an approval follows the calendar
- **Status:** approved
- **Date:** 2026-11-27
- **Rule:** A professor cannot move a class to a date that is a `HOLIDAY` or an `EXAM_SESSION` (D-028) for the faculty that teaches it or for the faculty of the new room (a campus room follows the all-faculties periods). It is judged per faculty, never for the whole university: faculties differ (two semesters with two sessions, or four modules with four). An activity of type EXAM may move only within an exam session of the faculty of every one of its groups, never onto a holiday; the new room's faculty need not be in a session (D-030). The teaching faculty is the planning unit's; for a class already moved (no unit), the units of its groups' other activities. The move endpoint refuses it (400), and the availability of that date shows every module as unavailable ("Holiday.", "Exam session." or, for an exam, "Not an exam session.") and leaves out rooms of a faculty that has no classes that day. A pending booking cannot be approved when its date has since become a holiday, or an exam session its times do not fit (400); it can still be rejected.
- **Why:** The user: a professor should not be able to move a class into a holiday, and classes cannot be moved during an exam session as there are no classes (2026-11-27). Approvals: review finding 9 on PR #37, which the user asked to address.
- **Rejected:** none stated
- **Evidence:** backend/app/moves.py, backend/app/availability.py, backend/app/academic_calendar.py, backend/app/routers/admin_bookings.py, backend/tests/test_calendar_checks.py
- **Change 2026-11-30:** an exam can no longer be moved out of the session (review of PR #39; the user chose "only within a session").
- **Source:** user (2026-11-27, 2026-11-30) · confidence high
- **Confirmed:** 2026-12-01

## D-030 · Exams are scheduled in half hours, only in the groups' exam session
- **Status:** approved
- **Date:** 2026-11-27
- **Rule:** In an exam session a time is on the hour or the half hour, a slot lasts at least one hour and lies between 08:00 and 22:00. The same rule covers exams and room bookings (`planning.session_window`). The timetable draws an exam-session week in whole-hour rows and offers a free slot only for a whole free hour; a half-hour time is chosen in the booking form or the exam dialog. A professor schedules an exam only for their own subject and one or more of its groups, on a date that is today or later and is an `EXAM_SESSION` for the faculty teaching every chosen group (D-028). The room's faculty need not be in a session but must not be on holiday. The professor, every group and the bookable room must be free for the whole interval (overlap). The exam is a one-off `EXAM` activity, approved at once. Outside a session, courses, moves and bookings stay on the 90-minute modules.
- **Why:** Exams are not 90-minute courses, and one grid for the whole session leaves no half-hour gaps between exams and bookings. The user decided this on 2026-11-26 and 2026-11-27 (answers on the end time, bookings and faculty).
- **Rejected:** an end time of 21:30; whole-hour room bookings beside half-hour exams; requiring the room's faculty to be in a session too.
- **Evidence:** backend/app/planning.py (session_window), backend/app/exams.py, backend/app/academic_calendar.py (all_in_exam_session), backend/tests/test_professor_exams.py, backend/tests/test_bookings_academic_periods.py
- **Source:** user (2026-11-26, 2026-11-27) · confidence high
- **Confirmed:** 2026-12-01

## D-032 · An import never deletes, keeps a different class apart, and holds back large losses
- **Status:** approved
- **Date:** 2026-11-29
- **Rule:** The pipelines delete nothing, from the command line or the panel. They load only files downloaded in the same run, into current planning units. An imported weekly class is the same class only with the same room, day, week pattern, times, professor (same id or same name) and study groups; otherwise the old row is set `CANCELLED` and keeps its moves, a new row is added (the old one is restored if it returns), and a replaced class that had moves is listed for review. A class that left the feed is `CANCELLED`. A faculty that would have more than 10% of its live imported classes cancelled or replaced is left completely unchanged until an admin confirms it (panel, or `--allow-cancel` on the command line). Admin-edited classes, admin room fields (D-024), bookings, moves and exams are not written, except that a professor whose id changes at the source gets the new id on every activity and account that pointed at the old one (full runs). A professor with an account keeps the stored email when the source changes it. Changed emails, professors no longer listed and groups left with no class are reported; nothing is relinked or removed for them. One run at a time across the panel and the command line (a database lock). Finished faculties stay saved when a run fails; each run is recorded with its report and finished faculties. Overlaps are listed and both sides kept.
- **Why:** The audit of 2026-11-29 showed gaps in D-031 and that it was wrong about id changes. The user approved the six rules and the plan on 2026-11-29.
- **Rejected:** keeping a class's identity by slot only (a move would apply to a different class); applying additions while holding cancellations (double bookings); storing a changed email for a professor with an account; one transaction for a whole run.
- **Evidence:** etl/schedule/loader.py, etl/professors/load.py, etl/lock.py, backend/app/data_import.py
- **Source:** user (2026-11-29) · confidence high
- **Confirmed:** 2026-11-29

## D-033 · Overlaps are listed for an admin to accept, never changed
- **Status:** approved
- **Date:** 2026-11-29
- **Rule:** A conflict is two things that overlap in time and share a room, a professor or a student group, at least one of them an imported class; the others are imported classes, classes and exams added here, and approved bookings. Pending bookings do not count. The check runs after every timetable load, from the panel or the command line, from today on; two weekly classes that keep meeting are one conflict. An admin accepts conflicts, one or many at a time; an accepted one does not show again until one side changes its time, room, professor or groups. Accepted conflicts are not listed and cannot be un-accepted. The check moves, cancels and deletes nothing; editing from the list is not built.
- **Why:** The user approved persisting the conflict list so that intentional overlaps do not resurface on later runs (2026-11-29).
- **Rejected:** a view of accepted conflicts with undo (user, 2026-11-29).
- **Evidence:** backend/app/conflicts.py, backend/tests/test_conflicts.py
- **Source:** user (2026-11-29) · confidence high
- **Confirmed:** 2026-11-29

## D-034 · An imported class is named by its subject
- **Status:** approved
- **Date:** 2026-11-30
- **Rule:** The schedule loader names a class with the subject the ULBS feed gives. A slot that holds several subjects is one row named with each subject once, sorted, joined by " / " and cut at 255 characters. A slot with no subject is named "Didactic Activity". A later import renames rows it may write; admin-edited rows and moved copies keep their name.
- **Why:** A professor's exam subjects are grouped by class name (C-011), so one generic name left a single subject. The user chose real names, joined (2026-11-30). It replaces the earlier answer that every row is named "Didactic Activity".
- **Rejected:** storing the subjects of a slot separately (needs a migration); keeping "Didactic Activity" and typing the exam title.
- **Evidence:** etl/schedule/loader.py (activity_values), etl/schedule/tests/test_loader.py
- **Source:** user (2026-11-30) · confidence high
- **Confirmed:** 2026-11-30

## D-035 · Five priority levels; a booking stores the level of its owner's role
- **Status:** approved
- **Date:** 2026-12-01
- **Rule:** Priority is an integer 1-5; a higher number wins a bump: 5 COURSE (every didactic activity: course, lab, seminar), 4 EXAM, 3 FACULTY_EVENT, 2 STUDENT_ORG, 1 STUDENT. The names live in `Priority` (`backend/app/models/enums.py`); `activities.priority` is checked 1-5. A booking stores its priority when it is made (`booking_priority`, checked 1-3): ADMIN → FACULTY_EVENT, STUDENT_ORG → STUDENT_ORG, STUDENT and PROFESSOR → STUDENT. A later role change does not change it.
- **Why:** The user's business rules and answers of 2026-12-01 for the priority bump system. Supersedes D-007.
- **Rejected:** working the priority out from the owner's current role each time; keeping the name OFFICIAL_FACULTY.
- **Evidence:** backend/app/models/enums.py, backend/app/models/booking.py, backend/app/routers/bookings.py, backend/alembic/versions/20261201_a2f7c9e4b1d8_bump_priority_requirements.py, backend/tests/test_priority.py
- **Source:** user (2026-12-01) · confidence high
- **Confirmed:** 2026-12-01

## D-036 · Room requirements are stored on bookings and activities; what a replacement room needs
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-12-01
- **Rule:** `bookings` and `activities` hold nullable `required_seats` (above 0), `needs_projector` and `needs_boards` (a list of board kinds). NULL means the values of the current room (for boards: the kinds the room has, "none" counting as no board; an empty list is no board needed). A replacement room must be bookable, have a known capacity of at least the required seats, have a known projector when one is required, and have every required board kind known to be there (an AND; a room with unspecified boards never matches).
- **Why:** The replacement search of the priority bump system needs recorded requirements (user, 2026-12-01). Stored on activities too, so a move into a larger room does not raise what is required later. Boards added on 2026-12-03 (user: all boards of the current room, unknown boards not allowed, stored like the others).
- **Rejected:** columns on bookings only.
- **Evidence:** backend/app/room_eligibility.py, backend/app/models/activity.py, backend/app/models/booking.py, backend/tests/test_room_eligibility.py, backend/app/bump_snapshot.py (the current-room fallback), backend/app/bump_commit.py (writes the columns on a move), backend/alembic/versions/20261203_e7a4c1d9b568_bump_board_requirements.py.
- **Source:** user (2026-12-01) · confidence high

## D-037 · The bump is planned as an all-or-nothing dry run, in a fixed search order
- **Status:** approved
- **Date:** 2026-12-01
- **Rule:** A higher level (D-035) can take a slot from a strictly lower one. The whole chain is planned first without writing, and is committed only if it resolves.
  1. **Who triggers:** a professor moving a didactic activity or an exam, or scheduling an exam, an admin booking a faculty event, a student organization booking when an admin approves it (the admin sees the full plan; the organization may send the pending request over lower levels once it confirms). Student bookings never bump; a professor's own room request is a student booking.
  2. **Target room:** an occupant of equal or higher level blocks; so does a lower one starting in less than 2 hours. A professor moving a class may sit beside their own classes, also in the same room, if the groups are free. The new activity's groups or professor being busy elsewhere blocks.
  3. **Each bumped item, whole:** same time: free room of its faculty, lower-level room of its faculty, free room elsewhere, lower-level room elsewhere. Else the nearest free slot on the same day or the next, earlier or later, at least 2 hours from now (ties: original room, same faculty, smallest room). The same time wins even when it costs a student booking its slot. Rooms as in D-036; ties in a tier go to the smallest. Campus rooms count as their own faculty.
  4. **Calendar:** never onto a holiday; modules in teaching weeks and half hours in an exam session; an exam stays in its groups' session with groups and professor free, keeps its times in a same-time move, and is never moved onto a weekend (it may change room on one). Only bookings are moved onto a weekend.
  5. **No replacement:** a student booking is cancelled; anything else blocks the whole plan.
  6. **Pending bookings** never block and are not shown to the initiator; those overlapping the new activity or a replacement are rejected with an automatic reason on commit, also when nothing has to move.
  7. **After commit:** moved items are approved at once, with no deadline to answer. Owners can cancel any future booking of theirs; a professor can move a moved exam again, and can cancel any future exam that is theirs. A commit that moves or cancels something sends back the preview's `plan_token`; if the plan changed since the preview, nothing is committed and the new plan is shown.
  8. **Emails:** the owner of a bumped, cancelled or rejected booking; the professor of a bumped exam; the owner who cancels their own booking or request; and, for every move or cancellation of a class or exam, each student whose study formation is one of its groups.
- **Why:** The user's business rules and answers of 2026-12-01.
- **Rejected:** a deadline to accept a replacement (the course brief mentions one); committing part of a chain; preferring a later free slot over a same-time room that cancels a student.
- **Evidence:** backend/app/bump_engine.py, backend/app/bump_snapshot.py, backend/tests/test_bump_engine.py, backend/tests/test_bump_snapshot.py. Rules 2 to 6 are in the dry run; `backend/app/bump_commit.py` commits a plan and `backend/app/bump_api.py` connects it to the four endpoints (backend/tests/test_bump_api.py). Rule 8 is in `backend/app/bump_emails.py` (emails for a cancelled class or exam wait for that action). The preview and confirmation screens are `frontend/js/bump-preview.js` with the move and exam dialogs, the booking form and the admin's pending requests (frontend/tests/unit/bump-preview.test.js). Owner cancellation and exam cancellation are in the API and on the Bookings and timetable screens (backend/tests/test_cancellations.py, frontend/tests/unit/cancel-screens.test.js).
- **Source:** user (2026-12-01) · confidence high
- **Confirmed:** 2026-12-01

## D-038 · End-to-end tests use Playwright, on the host, with their own Compose stack
- **Status:** approved
- **Date:** 2026-12-01
- **Rule:** End-to-end tests use Playwright (Chromium) in `e2e/`, as a dev-only tool that no page loads, and run on the host. Their stack is `docker-compose.e2e.yml`, with its own throwaway database whose name ends in `_e2e`; it never reads `.env` and never sends real email. They run as a separate CI job, not in `scripts/test-all.mjs`. This is an exception to D-004 (one compose file) and to "run the tools through docker compose" (AGENTS.md).
- **Why:** The user journeys are too many to test by hand, and the headed and UI modes need a browser on the host (user, 2026-12-01; issue #48).
- **Rejected:** Cypress; a test-login endpoint in the app; running against the development database.
- **Evidence:** issue #48
- **Source:** user · confidence high
- **Confirmed:** 2026-12-01

## D-039 · ULBS's timetable for a group decides which classes it also attends
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-11-30
- **Rule:** The schedule import links a group or subgroup (ULBS levels 0 and 1) to every class that ULBS's timetable for it lists, besides its own entries, except classes of its own subgroups. Year formations are not asked, and no year or name is worked out. A group whose timetable cannot be read keeps its links and is reported. These added links are not part of a class's identity (D-032). Admin-edited classes are not written; the groups they miss are reported.
- **Why:** Courses shared by a year are registered to the year formation, so a subgroup's timetable showed only its labs. The weekly schedule also holds entries that ULBS's own subgroup timetable leaves out and that a student of ISM_31/1 confirmed are wrong. The user chose the subgroup's timetable as the answer (2026-11-30).
- **Rejected:** following ULBS's parent links to the year (shows the wrong entries); a naming rule; separate attendance tables (a migration for the same view).
- **Evidence:** etl/schedule/download.py (fetch_formation_classes), etl/schedule/loader.py (Attendance), etl/schedule/tests/test_formation_classes.py
- **Source:** user (2026-11-30) · confidence high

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
