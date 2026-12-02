# Decisions · Authentication and users

> Entries of `DECISIONS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../DECISIONS.md`](../DECISIONS.md).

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

## D-025 · Admins invite users by email; an invitation admits a new account; admin-set roles persist
- **Status:** approved
- **Date:** 2026-11-25
- **Rule:** An admin invites an email with a non-admin role (STUDENT, PROFESSOR, STUDENT_ORG; never ADMIN) through `user_invitations`. An invitation is pending until used, expires 48 hours after it is created, and is revoked if the admin revokes it. When an admin creates an invitation, only an expired pending invitation for the same email is revoked first; an unexpired pending invitation for that email still gives 409. At most one pending invitation per email. The invite link is `/login?invite=<token>`. The login page passes the token to `/auth/login`, which keeps it in the session; the Google callback consumes it. On a new account (no user row with that email or Google id), a pending, unexpired invitation whose token and email match the sign-in gives the invitation's role, after the professor list and before the `@ulbsibiu.ro` and 403 rules. The invitation becomes `accepted`. A role an admin sets (on the Users tab or through an invitation) is kept on every later sign-in, from any address, and a sign-in does not overwrite it (`users.role_set_by_admin`). An account whose role was set this way is not refused for its address. The invitation token is stored in plain text, so an admin can copy the link again: an accepted trade-off.
- **Why:** The user needs a way to add student organization representatives and other users outside the professor list. Admin-set roles must survive the next sign-in (D-020 would otherwise reset them). The user decided this on 2026-11-25, with the answers below the plan.
- **Rejected:** a new registration page with a password (Q-007: Google only); an invitation admitting an existing account (only new accounts); overwriting an admin-set role on sign-in.
- **Evidence:** backend/app/auth.py (resolve_user, decide_role), backend/app/invitations.py, backend/app/models/user_invitation.py, backend/alembic/versions/20261125_b7e2d4a9c013_user_invitations.py, backend/alembic/versions/20261125_c4d1e8f2a7b9_user_role_set_by_admin.py, backend/alembic/versions/20261125_d5a9f0c3b8e1_invitation_expiry_48_hours.py, backend/alembic/versions/20261125_e6b0a1d4c9f2_users_created_at.py, backend/tests/test_user_invitations.py, backend/tests/test_invitation_sign_in.py, backend/tests/test_admin_users.py
- **Source:** user (plan answers 1 to 6, 2026-11-25; wording tweaks 2026-11-25) · confidence high
- **Confirmed:** 2026-11-25
