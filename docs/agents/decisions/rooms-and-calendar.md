# Decisions · Rooms and calendar

> Entries of `DECISIONS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../DECISIONS.md`](../DECISIONS.md).

## D-017 · Admin off-limits marks are stored in an off_limits table
- **Status:** approved
- **Date:** 2026-11-19
- **Rule:** An admin can mark one or more days as off limits, for the whole period or a set period. An admin can mark a room as off limits for one or more days, or for a time window within a day. These marks live in an `off_limits` table. The scope of a day mark (whole university or one faculty) is open in Q-014.
- **Why:** The user described these rules. A table keeps the marks separate from the imported schedule.
- **Rejected:** none stated
- **Evidence:** docs/agents/OPEN-QUESTIONS.md (Q-010, Q-014)
- **Source:** user · confidence high
- **Confirmed:** 2026-11-19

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
