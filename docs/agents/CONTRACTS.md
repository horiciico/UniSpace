# Contracts — UniSpace

<!-- graffino-agentic:begin v1 -->
> Promises across a boundary. **Provided:** this repo owns the contract; the text
> lives here only. **Consumed:** a link to the provider's entry plus the fields this
> repo relies on. **External:** what we rely on from a third-party service.
> Changing a provided contract is a PROPOSAL (AGENTS.md → The gate) and the plan
> lists the consumers' files too. Status: `approved` · `proposed` · `superseded-by`.
<!-- graffino-agentic:end -->

## Index
- C-001 · GET /health · provided
- C-002 · Auth routes (Google sign-in and admin sign-in) · provided
- C-003 · Timetable and free-room API (/api/*) · provided
- C-004 · PUT /api/me/study-profile · provided
- C-005 · Room bookings API (/api/bookings) · provided
- C-006 · Admin booking review API (/api/admin/bookings) · provided
- C-007 · Admin room attributes API (/api/admin/classrooms) · provided
- C-008 · Admin users and invitations API (/api/admin/users, /api/admin/invitations) · provided
- C-009 · Professor's own timetable, movable activities and availability (/api/professors/me/*) · provided
- C-011 · Professor's subjects and exam scheduling (/api/professors/me/subjects, /me/exams) · provided
- C-012 · Admin data import API (/api/admin/data-import) · provided
- C-010 · Academic calendar API (/api/academic-periods, /api/admin/academic-periods) · external
- C-013 · Calendar export and feed API (/api/calendar/*) · external
- C-014 · Announcements API (/api/announcements) · external

---

## Provided

### C-001 · GET /health
- **Status:** approved
- **Interface:** HTTP `GET /health` on the backend (port 8000 locally).
- **Consumers:** the browser, through nginx on the same origin (`/health`, see `infra/nginx/default.conf`). The frontend does not call it from code yet.
- **Shape:** 200 with `{"status": "ok"}`. No other fields.
- **Rules:** No auth. Any change to the shape is a PROPOSAL.
- **Evidence:** backend/app/routers/health.py:7; consumer link in frontend/pages/shared/index.html
- **Source:** code · confidence high
- **Confirmed:** 2026-12-01

### C-002 · Auth routes (Google sign-in and admin sign-in)
- **Status:** approved
- **Interface:** HTTP on the backend, no `/api` prefix, also proxied by nginx on the frontend origin (`:8080` locally): `GET /auth/login` (redirect to Google), `GET /auth/callback` (Google redirect URI; resolves the role, sets the session cookie, 303 to `POST_LOGIN_URL`), `POST /auth/admin-login` (admin sign-in with `.env` credentials, D-021), `GET /auth/me`, `GET /auth/admin` (204 for ADMIN, 403 otherwise, 401 signed out), `POST /auth/logout`.
- **Consumers:** nginx (`infra/nginx/default.conf`: `auth_request` on `/auth/me` and `/auth/admin`; turns `/auth/callback` 403 and 400 into `/login?error=denied|failed`); the frontend (`frontend/js/auth.js` reads `/auth/me` and posts `/auth/logout`; `frontend/pages/shared/login.html` links `/auth/login`).
- **Shape:** `/auth/me` returns 200 `{"id", "email", "name", "role", "faculty_id", "study_formation_id", "needs_onboarding", "picture"}` or 401 (the last four are nullable / specific; D-022). `/auth/logout` returns 204. `/auth/admin-login` takes `{"username", "password"}`: 200 with the same user shape and the session cookie, or 401 `{"detail": "Invalid admin credentials."}`. Rejections are 403 `{"detail": ...}` with the text "Access denied. Login is restricted to @ulbsibiu.ro accounts or registered faculty members." Google failures are 400.
- **Rules:** the role is resolved on every sign-in as in D-020. An email in `professors` is a PROFESSOR on any domain; an `@ulbsibiu.ro` address with the matching `hd` claim is a STUDENT; anything else is a 403. Google accounts must have a verified email. Linking a seeded row with no Google id is allowed when the rule above admits it.
- **Change 2026-11-23:** `/auth/me` and the sign-in responses carry `faculty_id`, `study_formation_id` and `needs_onboarding` (D-022). Consumer: `frontend/components/onboarding.js`; the rest of the frontend reads the user as before.
- **Change 2026-11-24:** `/auth/me` and the sign-in responses carry `picture` (Google profile picture URL, nullable). Consumer: `frontend/components/header.js`.
- **Evidence:** backend/app/routers/auth.py, backend/app/auth.py, backend/app/routers/auth.py (admin_login), infra/nginx/default.conf (`location /auth/`)
- **Change 2026-11-25 (D-025):** `GET /auth/login` takes an optional `invite` query parameter (the token from `/login?invite=`, up to 128 characters); it is kept in the session and consumed by `GET /auth/callback`. A new account with a valid, pending, unexpired invitation whose email matches the Google email gets the invitation's role (after the professor list, before the `@ulbsibiu.ro` rule) and the invitation becomes `accepted`. A role an admin set is kept on every sign-in (`users.role_set_by_admin`). Consumers: `frontend/pages/shared/login.html` and `frontend/js/pages/login.js` (pass `invite` to `/auth/login`).
- **Source:** user (decisions D-020 and D-021, 2026-11-23) · code · confidence high
- **Confirmed:** 2026-11-23

### C-003 · Timetable and free-room API (/api/*)
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Interface:** HTTP JSON on the backend, same origin, through nginx at `/api/`. Signed in only: nginx checks `/auth/me` first and answers a signed-out request with 401 (no redirect). Every route is `GET`.
- **Consumers:** `frontend/js/api.js` (the only fetch wrapper); `frontend/js/pages/free.js` (Liber acum); `frontend/js/pages/timetable.js` (Orar); `infra/nginx/default.conf` (the gate).
- **Shape:**
  - `GET /api/faculties` → `[{id, code, name}]`, by name.
  - `GET /api/groups?faculty_id=UUID` (required) → `[{id, name, faculty_id}]`: groups with an activity in a planning unit of the faculty.
  - `GET /api/professors?faculty_id=UUID` (required) → `[{name}]`: professors named on the faculty's activities (a joint listing is split).
  - `GET /api/classrooms?faculty_id=UUID|campus` (optional) → `[{id, name, faculty_id, capacity, is_bookable, is_field_verified}]`. `campus` means no owning faculty.
  - `GET /api/classrooms/free?faculty_id&date=YYYY-MM-DD&start_time=HH:MM&end_time=HH:MM&min_capacity&has_projector=true&board_types=whiteboard,smartboard&only_verified=true` → `[{id, name, faculty_id, faculty_name, capacity, has_projector, has_outlets, board_types, is_field_verified, free_until}]`. Only bookable rooms. `has_projector=true` keeps rooms that have one (false or absent: no filter). `board_types` is a comma list of `whiteboard`, `blackboard`, `smartboard`: a room must have all of them (AND), a room with no board set never matches, empty or absent is no filter; an unknown kind or `none` is 400. Bookings are whole modules (08:00-09:30, 09:40-11:10, ... 19:40-21:10, see backend/app/planning.py MODULES): with `start_time` only, the module that contains that time (or the next one during a break) is searched, so an exact local time gives its module; with `end_time` too, `start_time` must be a module start and `end_time` a module end, and `end_time` after `start_time`. Without `start_time`, the current time in Europe/Bucharest is used. On the current day nothing is bookable after 21:10; later days are bookable by module, and a start-only search on a later day after 21:10 returns no rooms. `free_until` is the next start that day, or 21:10 when nothing follows. Sorted: verified first, then the latest `free_until`, then name.
  - `GET /api/schedule` with exactly one of `group_id=UUID`, `professor=NAME`, `room_id=UUID`, plus optional `date=YYYY-MM-DD` and optional `faculty_id=UUID` → `{week_start, week_end, week_number, parity, entity_type, entity_label, items}`. The week is Monday to Sunday. The week number and parity come from one planning unit: the faculty's unit that covers the week when `faculty_id` is given; without it, the unit most of the entity's recurring activities use in weeks covering this one. `week_number` and `parity` are null when there is no such unit. With `group_id` or `professor`, only that unit's recurring activities are drawn (a faculty with no unit for the week shows none). With `room_id`, the recurring activities of every unit are drawn, whatever `faculty_id` is. One-off rows (no unit) are always included. Each item: `{id, title, activity_type, priority, day_of_week, date, start_time, end_time, parity, room_id, room_name, professor, groups, is_recurring}`.
- **Rules:** `day_of_week` is ISO (1 = Monday, D-008). Parity follows the week of each activity's own planning unit (D-014). `id` values are UUIDs; times are `HH:MM`. Errors: 400 for a missing or repeated entity, a bad `faculty_id`, a time that is not a module boundary, or a search on the current day at or after 21:10 (no module left); 401 when signed out; 404 for an unknown group or room; 422 for an invalid parameter (FastAPI).
- **Evidence:** backend/app/routers/classrooms.py, backend/app/routers/lookups.py, backend/app/routers/schedule.py, backend/app/planning.py, backend/tests/test_timetable_api.py, infra/nginx/default.conf (`location ^~ /api/`)
- **Change 2026-11-30 (2):** a group's links now include the classes ULBS's timetable for it lists (D-039), so with `group_id` the items include shared year courses, and an item's `groups` can name several groups and subgroups. Same shape. Consumer: `frontend/js/pages/timetable.js` (no change needed).
- **Change 2026-11-30:** with `room_id`, recurring activities of every planning unit are drawn, so a room shared by faculties no longer looks free while another faculty uses it (user approved). Consumer: `frontend/js/pages/timetable.js` (no change needed).
- **Change 2026-11-22:** `faculty_id` added to `/api/schedule`; the timetable shows one planning unit (user request). Consumer: `frontend/js/pages/timetable.js` sends it.
- **Source:** user (asked for the endpoints and their gating, 2026-11-22) · code · confidence high
- **Change 2026-11-22 (2):** free-room search uses whole modules; `free_until` is never null (21:10 when nothing follows); `/api/classrooms/free` refuses times that are not module boundaries and any search after 21:10. Consumers: `frontend/js/pages/free.js`, `frontend/js/modules.js`. (user request)
- **Change 2026-11-24 (5), issue #23:** `GET /api/bookings/my` and the booking responses now carry `decided_at` and `decision_message` (C-006). Consumer: `frontend/js/pages/bookings.js` (the note on a decided request).
- **Change 2026-11-24 (4):** with `room_id`, `GET /api/schedule` also returns the room's APPROVED bookings of the week (C-005) as items with `activity_type` `BOOKING`, `priority` null, `is_recurring` false, `groups` [] and `professor` null. Pending and cancelled bookings are not shown, and a group or professor timetable never gets them. Consumers: `frontend/js/pages/timetable.js` (details: priority "Not specified"), `frontend/js/grid.js` (block `tt-block--booking`, legend).
- **Change 2026-11-24 (3), Q-017:** the timetable (`GET /api/schedule`) no longer shows a CANCELLED activity or an occurrence cancelled by an exception, and shows a moved occurrence on its new date and at its new time, with `day_of_week` = its new weekday. The free-room search and the booking check use the same rules. Consumers: `frontend/js/pages/timetable.js`, `frontend/js/grid.js` (places by `day_of_week`). Moves to another room are not handled yet (Q-018).
- **Change 2026-11-24:** approved bookings (C-005) hide a room from the free-room search, and each result gains `start_time` and `end_time` (the searched window). `free_until` is unchanged and also counts approved booking starts. Consumer: `frontend/js/pages/free.js` (no change needed; the new fields are additive).
- **Change 2026-11-24 (6), approved proposal P2:** `GET /api/classrooms` rows carry `has_projector` (nullable: NULL = unspecified), `board_type`, `access_notes` and `equipment_notes`. `GET /api/classrooms/free` keeps `has_projector` nullable (NULL is not "has a projector") and carries `board_type`, `access_notes` and `equipment_notes`. Consumers: `frontend/js/pages/timetable.js` (the room description, access notes only), `frontend/js/pages/admin-rooms.js`. Free Now (`frontend/js/pages/free.js`) no longer sends `only_verified` from the page; the parameter stays in the API. Access notes are not shown on the Free Now card.

### C-004 · PUT /api/me/study-profile
- **Status:** approved
- **Interface:** HTTP `PUT /api/me/study-profile` on the backend, through nginx at `/api/` (signed in only). Body: `{"faculty_id": UUID, "study_formation_id": UUID}`.
- **Consumers:** `frontend/js/api.js` (`saveStudyProfile`); `frontend/components/onboarding.js` (the first-sign-in dialog).
- **Shape:** 200 with the user shape of C-002 (`needs_onboarding` false once saved). 401 when signed out. 403 `{"detail": "Only students choose a faculty and a study formation."}` for a non-student. 422 `{"detail": "That study formation is not in the chosen faculty."}` when the formation is not in the faculty's list (`GET /api/groups?faculty_id=`, C-003).
- **Rules:** only a STUDENT may save; the formation must belong to the faculty. A later sign-in keeps the saved choice. Nothing else on the user changes.
- **Evidence:** backend/app/routers/study_profile.py, backend/app/routers/lookups.py (faculty_groups), backend/tests/test_study_profile.py
- **Source:** user (plan approved, 2026-11-23; decision D-022) · code · confidence high
- **Confirmed:** 2026-11-23

### C-005 · Room bookings API (/api/bookings)
- **Status:** approved
- **Interface:** HTTP JSON on the backend, same origin, through nginx at `/api/`. Signed in only (401 otherwise).
- **Consumers:** `frontend/js/api.js` (the wrappers); `frontend/js/pages/bookings.js` (the Bookings page, `frontend/pages/shared/bookings.html`); `frontend/js/bookings.js` (the link format); `frontend/js/pages/timetable.js` and `frontend/js/grid.js` (room view: free modules link to the page); `frontend/js/pages/free.js` (each card's Book action).
- **Shape:**
  - `POST /api/bookings` with `{classroom_id, specific_date, start_time, end_time, title}` → 201 with the booking. Any signed-in role can book. An ADMIN's booking is `approved` at once; any other role's is `pending`. `title` is trimmed, 1 to 255 characters.
  - `GET /api/bookings/my` → `[{id, classroom_id, room_name, faculty_name, specific_date, start_time, end_time, title, status, created_at}]`. Upcoming first (date and start ascending, newest created on a tie), then past ones, most recent first. `faculty_name` is the room's faculty name, or `null` when the room has none (the frontend shows "Campus", D-012).
  - `DELETE /api/bookings/{id}` → 200 with the booking, status `cancelled`. Only the owner: a `pending` request, or an `approved` booking that has not started yet (409 otherwise). The row is kept and the owner is emailed.
- **Times:** local, without a time zone; a time with one is a 422.
- **Rules:** Times are `HH:MM` and must be whole ULBS modules (planning.MODULES), start before end. A start earlier than now (Europe/Bucharest) is refused. A room that is not bookable is 400; an unknown room is 404. A clash with a recurring activity (on its weeks and parity) or with an `approved` booking is 409 with the clashing times in `detail`; cancelled activities and occurrences cancelled by an exception do not clash (Q-017). `pending` bookings never clash. Errors: 400 bad input, 401 signed out, 403 another user's booking, 404 unknown id, 409 state or clash.
- **Evidence:** backend/app/routers/bookings.py, backend/app/models/booking.py, backend/tests/test_bookings_api.py
- **Source:** user (2026-11-24: any signed-in user books; admins auto-approve; the defaults for errors, cancel, ordering and fields) · code · confidence high
- **Link:** the Bookings page reads `/bookings/?faculty_id=UUID|campus&room=UUID&date=YYYY-MM-DD&start=HH:MM&end=HH:MM` (values optional, malformed ones dropped; `frontend/js/bookings.js`).
- **Change 2026-11-24 (2):** `faculty_name` is `null` for a room with no faculty (user request, D-012), not the text "Campus".
- **Change 2026-12-01 (D-037), approved by the user:** every booking response also carries `system_reason`: `null`, `no_replacement` (bumped with nothing else free: `cancelled`) or `room_taken` (a pending request whose room was taken: `rejected`). Such a booking has no `decision_message`; the Bookings page shows the reason's text in the selected language. Consumer: `frontend/js/pages/bookings.js` (keys `bookings.system.*`).
- **Change 2026-12-01 (D-037), approved by the user:** `POST /api/bookings` takes `?dry_run=true` (200 with the plan, nothing written) and the body fields `allow_bump` (default false) and `plan_token`. The plan is `{resolvable, blocking_reason, moves, cancellations, plan_token}`; a move is `{kind, id, title, level, from, to}`, a cancellation the same without `to`; `from` and `to` are `{room_id, room_name, date, start_time, end_time}`. No owner names or emails, and no pending requests. An admin's booking and an organization's request outrank students': when something would move or be cancelled the answer is 409 `{detail, plan}` unless `allow_bump` is true and `plan_token` matches the current plan; an unresolvable or changed plan is always 409. An organization's request stays `pending` and moves nothing. An admin's booking rejects the pending requests it overlaps. Student and professor requests behave as before. No frontend consumer sends the new fields yet.
- **Change 2026-12-01 (D-037), approved by the user:** an owner can cancel an approved booking that has not started; every own cancellation sends the owner an email. The Bookings page offers it, with a confirm step for an approved booking (`frontend/js/pages/bookings.js`).
- **Confirmed:** 2026-12-01

### C-006 · Admin booking review API (/api/admin/bookings)
- **Status:** approved
- **Interface:** HTTP JSON, signed in as ADMIN only (403 for any other role, 401 when signed out).
- **Consumers:** `frontend/js/pages/admin-bookings.js` (Pending requests tab), `frontend/js/pages/admin-history.js` (Booking history tab, 15 a page), `frontend/js/api.js`; the admin page `frontend/pages/admin/index.html` (designs: docs/design/mocks/DS-unispace-admin-bookings.html, DS-unispace-admin-history.html).
- **Shape:**
  - `GET /api/admin/bookings/pending` → `[{id, classroom_id, room_name, faculty_name, specific_date, start_time, end_time, title, status, created_at, decided_at, decision_message, requester: {name, email, role}}]`, oldest first. `faculty_name` is null for a room with no faculty.
  - `GET /api/admin/bookings?faculty_id=UUID|campus&classroom_id=UUID&status=pending|approved|rejected|cancelled&limit=1..200 (default 50)&offset=0` → `{items, total, limit, offset}`. Every booking, newest first (date, start time, then when it was made). `faculty_id=campus` is the rooms with no faculty. Items: `{id, classroom_id, classroom_name, faculty_id, faculty_name, specific_date, start_time, end_time, title, status, created_at, user_id, user_email, user_role}`. `total` counts all matches. Bad filter → 400 (faculty_id) or 422.
  - `POST /api/admin/bookings/{id}/cancel` with optional `{message}` (up to 100 characters; blank means none) → 200 with the booking, status `rejected`, `decision_message` and `decided_by_id`/`decided_at` set. Any user's booking that is `approved` and has not started yet (409 otherwise). 403 for non-admins. The admin's cancel is a rejection, so the requester sees the status and the message on `GET /api/bookings/my`.

  - `POST /api/admin/bookings/{id}/decision` with `{decision: "approve" | "reject", message?: string}` (message up to 100 characters; blank means none) → 200 with the booking. Only a `pending` booking can be decided (409 otherwise). An approval is checked for clashes again (409 with the clashing times). The decision keeps who decided (`decided_by_id`), when (`decided_at`) and the message (`decision_message`). An approval is also checked against the room's calendar: 400 when the date is a holiday, or an exam session the times do not fit (D-029).
- **Rules:** the requester sees the final status and `decision_message` on `GET /api/bookings/my` (C-005).
- **Evidence:** backend/app/routers/admin_bookings.py, backend/app/models/booking.py, backend/alembic/versions/20261124_3b4860b5bd9c_booking_decisions.py, backend/tests/test_admin_bookings.py
- **Source:** issue #23 (Add an admin page to review booking requests), user request · code · confidence high
- **Change 2026-12-01 (D-037), approved by the user:** the decision takes `?dry_run=true` (200 with the plan of C-005; never writes, also for a rejection) and `allow_bump`, `plan_token`. Approving an organization's request follows the bump rules of C-005 (409 `{detail, plan}`); approving a student's request behaves as before.
- **Confirmed:** 2026-12-01

### C-007 · Admin room attributes API (/api/admin/classrooms)
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Interface:** HTTP JSON on the backend, same origin, through nginx at `/api/`. Signed in as ADMIN only (403 for any other role, 401 signed out).
- **Consumers:** `frontend/js/pages/admin-rooms.js` (the Rooms tab on the admin page), `frontend/js/api.js` (`adminClassrooms`, `patchAdminClassroom`), `frontend/pages/admin/index.html`.
- **Shape:**
  - `GET /api/admin/classrooms?faculty_id=UUID|campus` (optional) → `[{id, name, faculty_id, capacity, is_bookable, has_projector, board_types, access_notes, equipment_notes}]`, by name. `board_types` is a list of `whiteboard`, `blackboard`, `smartboard`, `none`; `[]` is unspecified. `faculty_id=campus` is the rooms with no faculty; a bad id is 400.
  - `PATCH /api/admin/classrooms/{id}` with any of `is_bookable` (boolean, not null), `has_projector`, `board_types` (a list of `whiteboard`, `blackboard`, `smartboard`, `none`; each once, `none` only alone, `[]` or null clears it; a bad kind or `none` with another is 422), `access_notes` (up to 255 characters), `equipment_notes` (up to 500). Only the fields sent change. A null clears the field to unspecified; blank notes are stored as null; notes are trimmed. → 200 with the room. 404 for an unknown room, 422 for a bad value.
- **Rules:** set by an admin only; the classroom ETL never writes these fields (D-024).
- **Evidence:** backend/app/routers/classroom_attributes.py, backend/tests/test_classroom_attributes.py, backend/alembic/versions/20261124_f3a9c2d71e05_classroom_attributes.py
- **Source:** user (approved proposal P2, 2026-11-24) · code · confidence high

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

### C-009 · Professor's own timetable, movable activities and availability (/api/professors/me/*)
- **Status:** approved
- **Interface:** HTTP JSON on the backend, same origin, through nginx at `/api/`. Signed in as PROFESSOR only (401 signed out, 403 for any other role). A PROFESSOR with no `professors` row is unlinked (D-026): the first two return `linked: false` with empty lists, the availability endpoint is 403.
- **Consumers:** `frontend/js/api.js` (the wrappers); `frontend/js/pages/timetable.js` ("Orarul meu" view: the timetable and the movable list's button); `frontend/js/move.js` (the Move Activity dialog: the movable list, the availability, the bump preview, the move). Schedule Exam (PR 2) will reuse the availability endpoint.
- **Shape:**
  - `GET /api/professors/me/timetable?week_start=YYYY-MM-DD` (optional, default today; any date snaps to its Monday) → `{linked, professor_id, week_start, week_end, activities, faculties}`. `faculties` is `[{id, name}]`, by name: the faculties of the professor's weekly courses, also when the calendar hides them that week (D-028); empty when unlinked. `activities` are the timetable items of `GET /api/schedule` (C-003): `{id, title, activity_type, priority, day_of_week, date, start_time, end_time, parity, room_id, room_name, professor, groups, is_recurring}`. Parity, exceptions, cancellations and moves apply. No week number (a professor's week can span faculties).
  - `GET /api/professors/me/movable-activities` → `{linked, activities}`; activities are `{id, title, activity_type, day_of_week, start_time, end_time, room_name, is_recurring, specific_date, group_ids, groups}`. `group_ids` (UUIDs) feed the availability call; `groups` are the names, sorted. Weekly activities whose planning unit has not ended, and one-offs not yet past, not cancelled.
  - `POST /api/professors/me/activities/{activity_id}/move` with `{original_date, new_date, start_time, end_time, new_classroom_id}` → 200 `{id, original_date, date, start_time, end_time, room_id, room_name, title}`; `id` is the new one-off, the occurrence's new source of truth. A weekly occurrence gets an `activity_exceptions` row with `is_cancelled = true` and a new one-off row; a one-off gets a new one-off row and its old row is set `CANCELLED` (both marked `is_manually_modified`). The move is one atomic write. 400 when the occurrence does not exist, is already moved, the date is before today, the times are not whole modules, or the room is not bookable; 403 when the activity is not the professor's; 404 for an unknown activity or room; 409 with the clashing reasons when the room, the professor or a group is busy on `new_date`. Only the professor's own activities; the activity's groups are copied to the new one-off.
  - `GET /api/professors/me/availability?date=YYYY-MM-DD&group_ids=UUID&group_ids=UUID&exclude_activity_id=UUID` → `{date, professor_id, modules}`. `modules` is one entry per planning module of the day (`planning.MODULES`, 90 minutes, 08:00-21:10): `{start_time, end_time, available, conflict_reason, free_classrooms}`. `available` is false when the professor or any requested group has an occurrence in the module; `conflict_reason` names them, or is null. `free_classrooms` is `[{id, name, capacity, has_projector, is_field_verified, faculty_id, faculty_name}]` (`faculty_id` and `faculty_name` are null for a campus room; the modal's faculty filter uses them): bookable rooms with no occurrence and no approved booking in the module (pending bookings do not block). `exclude_activity_id` skips that activity's occurrence on `date` only. 404 for an unknown group. 422 without a date.
- **Change 2026-12-01 (D-037), approved by the user:** after a successful move the students whose study formation is one of the activity's groups are emailed the old and new room, date and time. Request and response are unchanged; a failed email never fails the move.
- **Calendar (D-029):** the move answers 400 when `new_date` is a holiday or an exam session for the teaching faculty or the new room's faculty (an EXAM activity: 400 on a holiday, or when the date is not an exam session for the faculty of every one of its groups). In the availability, a holiday or exam session of the `exclude_activity_id` activity's faculty makes every module unavailable with `conflict_reason` starting "Holiday." or "Exam session." ("Not an exam session." for an exam on any other day), and rooms of a faculty with no classes that day are not in `free_classrooms`.
- **Rules:** the professor is found by `LOWER(users.email) = LOWER(professors.email)`. The week and the availability use `planning.occurrences` (Q-017), so they match the timetable and the room search. Times are `HH:MM`.
- **Evidence:** backend/app/routers/professors.py, backend/app/professors.py, backend/app/availability.py, backend/app/moves.py, backend/tests/test_professor_timetable.py, backend/tests/test_professor_availability.py, backend/tests/test_professor_move.py
- **Source:** user (PR 1 steps 1 and 2 spec, 2026-11-26; answers on the time grid and exclude_activity_id, 2026-11-26) · code · confidence high
- **Change 2026-12-01 (D-037, 2), approved by the user:** the move takes `?dry_run=true`, `allow_bump` and `plan_token`, as in C-005. A room taken only by lower levels answers 409 `{detail, plan}` until confirmed; `detail` keeps the clash text. A professor's own classes no longer block their class move. The pending requests the new slot overlaps are rejected.
- **Change 2026-12-01 (D-037, screens), approved by the user:** both availability answers (this one and the interval in C-011) add `bumpable_classrooms`, same room shape: bookable rooms with at least one occurrence or approved booking in the time, all of a strictly lower level than what is being placed (the `exclude_activity_id` activity; in the interval without it, an exam). Empty in the day answer without `exclude_activity_id`. `free_classrooms` is unchanged, except that when the moved activity is a class, the professor's own classes neither make a module unavailable nor take their room.
- **Change 2026-12-01, approved by the user:** a refused move also carries `reasons: [{code, params}]` beside `detail`, and each availability module carries `conflict_reasons: [{code, params}]` (`[]` when available) beside `conflict_reason`. The codes are in `backend/app/refusals.py`; the dialogs show `refusal.<code>` from the dictionaries. A clash that answers 409 with a `plan` carries no codes.
- **Confirmed:** 2026-12-01

### C-011 · Professor's subjects and exam scheduling (/api/professors/me/subjects, /me/exams)
- **Status:** approved
- **Interface:** HTTP JSON on the backend, same origin, through nginx at `/api/`. Signed in as PROFESSOR only (401 signed out, 403 for any other role).
- **Consumers:** `frontend/js/api.js` (`professorSubjects`, `professorInterval`, `scheduleExam`); `frontend/js/exam.js` (the Schedule Exam dialog, opened from "Orarul meu").
- **Shape:**
  - `GET /api/professors/me/subjects` → `{linked, subjects}`. `subjects` is `[{name, groups: [{id, name}]}]`: the distinct subject names of the professor's activities that are not CANCELLED, sorted by name; each subject's groups are the groups taking part in any of its activities, sorted by name. An unlinked professor gets `{linked: false, subjects: []}`.
  - `POST /api/professors/me/exams` with `{subject_name, group_ids, exam_date, start_time, end_time, classroom_id}` → 201 `{id, title, activity_type: "EXAM", date, start_time, end_time, room_id, room_name, groups}`. Creates one one-off EXAM activity (priority EXAM, status APPROVED, is_manually_modified, the professor and the signed-in user) and one `activity_groups` row per group, in one atomic write.
  - `GET /api/professors/me/availability/interval?date=YYYY-MM-DD&start_time=HH:MM&end_time=HH:MM&group_ids=UUID&group_ids=UUID&exclude_activity_id=UUID` → `{date, professor_id, start_time, end_time, available, conflict_reason, free_classrooms, exam_session}`. `exam_session` says whether every requested group's faculty is in an exam session that day; rooms of a faculty on holiday are left out. Checks any start-end interval of the day (not only modules) by overlap, for the professor and the groups, and lists the bookable rooms free in it (same room shape as C-009). Approved bookings block a room. Used by the exam modal to validate live. 400 when end_time is not after start_time, 404 for an unknown group, 422 when a parameter is missing.
- **Rules:** 403 for a non-professor or an unlinked professor. 400 when the subject is not one the professor teaches, `group_ids` is empty or holds a group that is not taught in that subject, the date is before today, the times are not on the exam grid (D-030: on :00 or :30, at least 1 hour, between 08:00 and 22:00), the date is not an exam session for every chosen group's faculty, the room's faculty is on holiday, or the room is not bookable. 404 for an unknown room. 409 with the clashing reasons when the room, the professor or any chosen group is busy on `exam_date`. Subjects are matched by exact name. An imported class is named by its subject (D-034), so a mixed slot is one subject named "A / B".
- **Evidence:** backend/app/exams.py, backend/app/routers/professors.py, backend/tests/test_professor_exams.py
- **Change 2026-11-26 (D-030):** the exam times rule is the 30-minute grid, not the module grid; the interval availability endpoint is added. Approved by the user, 2026-11-26.
- **Change 2026-11-27 (D-030):** exams end by 22:00; the date must be in the groups' exam session; `exam_session` is added to the interval answer. Room bookings (C-005) in a session use the same half-hour rule.
- **Change 2026-11-30 (D-029, D-034):** imported subject names are real; an exam moves only within a session. Approved by the user.
- **Source:** user (Step 1 and Step 2 spec, Schedule Exam, 2026-11-26; exam times, 2026-11-26) · code · confidence high
- **Change 2026-12-01 (D-037), approved by the user:** `POST /api/professors/me/exams` takes `?dry_run=true` (200, nothing written), `allow_bump` and `plan_token`, as in C-005 and C-009.
- **Change 2026-12-01 (D-037, screens), approved by the user:** the interval availability adds `bumpable_classrooms`, as in C-009.
- **Change 2026-12-01 (D-037), approved by the user:** `POST /api/professors/me/exams/{id}/cancel` → 200 `{id, status: "CANCELLED"}`. Only the exam's own professor (403), only an exam (400), only before it starts and once (409), unknown 404. The row is kept and marked manually modified; the students of its groups are emailed. Consumers: `frontend/js/api.js` (`cancelExam`), `frontend/js/pages/timetable.js` (the details dialog in "Orarul meu").
- **Change 2026-12-01, approved by the user:** refusals carry `reasons` and the interval availability carries `conflict_reasons`, as in C-009.
- **Confirmed:** 2026-12-01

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

## Consumed

None yet.

## External

### PostgreSQL 16 · database
- **Interface:** the `postgres:16-alpine` image; SQL over the psycopg 3 driver.
- **We rely on:** a database at host `db`, port 5432, with the name, user and password from `.env`.
- **Known quirks:** none recorded.
- **Evidence:** docker-compose.yml (service `db`), backend/app/db.py:7

### nginx 1.27 · frontend server
- **Interface:** the `nginx:1.27-alpine` image serving files from `/usr/share/nginx/html`.
- **We rely on:** static file serving of `frontend/` on port 80 inside the container.
- **Known quirks:** none recorded.
- **Evidence:** docker-compose.yml (service `frontend`)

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
