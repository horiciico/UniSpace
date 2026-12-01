# Decisions superseded — UniSpace

<!-- graffino-agentic:begin v1 -->
> Decisions that no longer apply. **Never obeyed**; read only to explain old code or a
> past choice. Each points to the entry that replaced it. `ledger-lint.py --fix`
> keeps this file in sync: superseded entries move here from `DECISIONS.md`, and
> their index lines move here from its index.
<!-- graffino-agentic:end -->

## Index
- D-013 · Sign-in is Google only; the app stores no passwords · _superseded-by D-021_
- D-027 · The academic calendar (`academic_periods`) decides the time grid and whether weekly courses run · _superseded-by D-028_
- D-031 · An import updates and never deletes; an admin starts it from the panel · _superseded-by D-032_
- D-007 · Booking priority scale is 1 to 5 · _superseded-by D-035_

---

## D-013 · Sign-in is Google only; the app stores no passwords
- **Status:** superseded-by D-021
- **Date:** 2026-11-17
- **Rule:** Users sign in with their Google account (OAuth 2.0 through authlib). The backend stores no passwords and no password hashes. Access rules come from the verified Google claims and the invitation table (C-002).
- **Why:** The user decided this. A password store adds hashing, reset and lockout code, and a larger attack surface to secure. Google handles the credential and the second factor.
- **Rejected:** local accounts with bcrypt or argon2 hashes
- **Evidence:** backend/app/auth.py, backend/app/routers/auth.py, docs/agents/CONTRACTS.md (C-002)
- **Source:** user · confidence high
- **Confirmed:** 2026-11-17

## D-027 · The academic calendar (`academic_periods`) decides the time grid and whether weekly courses run
- **Status:** superseded-by D-028
- **Date:** 2026-11-26
- **Rule:** `academic_periods` rows (global, inclusive `start_date`..`end_date`, no overlaps) are set by an admin. For any date the type is the covering period's, or `TEACHING` when none covers it.
  - `TEACHING`: the 90-minute module grid; weekly recurring courses are active.
  - `EXAM_SESSION`: hourly grid 08:00 to 22:00, whole hours only, minimum 1 hour; weekly recurring courses are suppressed; exams and student bookings use the hourly grid.
  - `HOLIDAY`: weekly recurring courses are suppressed; new bookings are disabled.
  Overlap is enforced by the application helper; the database only checks `start_date <= end_date`. Changes to the grid, booking and free-room contracts (C-009 and others) are made task by task, each with its own PROPOSAL.
- **Why:** The user wants one source of truth for the timetable and for booking validation (spec "Academic Calendar", 2026-11-26).
- **Rejected:** per-faculty periods; a database exclusion constraint (user chose helper only).
- **Evidence:** backend/app/academic_calendar.py, backend/app/models/academic_period.py, backend/tests/test_academic_calendar.py (Task 1; later tasks add the grid and booking uses)
- **Source:** user (spec, answers and approval, 2026-11-26) · confidence high

## D-031 · An import updates and never deletes; an admin starts it from the panel
- **Status:** superseded-by D-032
- **Date:** 2026-11-27
- **Rule:** The schedule and professors pipelines delete nothing, from the command line or the panel. An imported weekly class of the loaded planning unit that is no longer in the feed is set `CANCELLED` (also when a move or a change request points at it) and set `APPROVED` again if it returns; a file with no class to store cancels nothing. Admin-edited classes, admin room fields (D-024), bookings, moves and exams are not written. An admin starts both pipelines, schedule then professors, for all faculties from the admin panel; the backend runs them in the background, one run at a time, loading only the files downloaded in that run. The professor load counts as full only when every faculty's file arrived. Afterwards the run lists the imported classes that clash with an approved booking, a moved class or an exam, and keeps both.
- **Why:** Rerunning an import must not lose saved activities, bookings or moves. The user decided this on 2026-11-27 (plan approved; vanished classes: cancel; clashes: keep and list).
- **Rejected:** deleting vanished rows; leaving them visible (a rescheduled class would show twice); resolving clashes automatically.
- **Evidence:** etl/schedule/loader.py (cancel_stale), backend/app/data_import.py, backend/tests/test_data_import.py, etl/schedule/tests/test_loader_db.py
- **Source:** user (2026-11-27) · confidence high

## D-007 · Booking priority scale is 1 to 5
- **Status:** superseded-by D-035
- **Date:** 2026-11-12
- **Rule:** Priority is an integer 1-5; a higher number wins a bump: 5 COURSE, 4 EXAM, 3 OFFICIAL_FACULTY, 2 STUDENT_ORG, 1 STUDENT. Enforced by a CHECK on `activity.priority`; the names live in `Priority` (`backend/app/models/enums.py`).
- **Why:** The user confirmed the chain course > exam > official faculty activity > student organization > student.
- **Rejected:** the schema brief's four levels with EXAM above COURSE
- **Evidence:** backend/app/models/enums.py:Priority, backend/app/models/activity.py
- **Source:** user · confidence high
