# Open questions · Rooms and calendar

> Entries of `OPEN-QUESTIONS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../OPEN-QUESTIONS.md`](../OPEN-QUESTIONS.md).

## Q-008 · How is the semester customized (holidays, breaks, inverted-parity weeks)?
- **Status:** answered
- **Blocks:** nothing now. `CUSTOM` parity (a CHECK keeps it unusable) and a weeks list on `activity` stay unbuilt: the answer does not ask for them.
- **Answer (user, 2026-12-03):** the admin customizes the academic calendar by programming the holidays, breaks and exam periods (the `academic_periods` rows, D-027 and D-028). Inverted-parity weeks are not of interest and are not built. The user has given this answer several times.
- **Who answers:** the user (the user will answer later; the rest is still open)
- **Answer (user, 2026-11-19, partly):** The active period (start and end) comes from the ULBS API, per planning unit (`planning_time_units`). Parity works by week, and the mapping is in Q-013. Still open: holidays, breaks, and inverted-parity weeks; and whether the CUSTOM parity and a weeks list are needed.
- **Note (user, 2026-11-22):** will be configured later. Stays open until then.
- **Proposed answer (agent, 2026-11-26, confirmed by the answer of 2026-12-03):** holidays and breaks are `academic_periods` rows set by an admin (types TEACHING, EXAM_SESSION, HOLIDAY; per faculty or for all faculties, D-028). Inverted-parity weeks, CUSTOM parity and a weeks list stay open. D-028 is approved; the question stays `investigating`-open until you confirm.

## Q-010 · Which days and rooms can an admin mark as off limits, and how is that stored?
- **Status:** answered
- **Answer (user, 2026-11-19):** Days: an admin marks one or more days, for the whole duration or for a certain period. Rooms: an admin marks a room for one or more days, or for a time period within a day. Stored in an `off_limits` table.
- **Blocks:** the admin off-limits feature. The scope of a day-level mark is open in Q-014.
- **Who answers:** the user

## Q-014 · Is a day-level off-limits mark for the whole university or for one faculty?
- **Status:** answered
- **Answer (user, 2026-11-22):** the admin selects the scope when setting the mark.
- **Answer (user, 2026-12-02):** two different things. (1) Holidays and breaks: the admin selects a day or days and marks them; no booking can be made in that period, and a day is blocked whole or not at all (no partial days at faculty or university level). So the duration is the days the admin selects, not a fixed semester or year. (2) Official faculty events: the admin books a room for as long as they want, limited only by the room being available. That is an ordinary booking by an admin (D-023), not a day block.
- **Blocks:** nothing now.
- **Who answers:** the user

## Q-017 · Should a cancelled or moved occurrence still block a room in the free-room search and in booking?
- **Status:** answered
- **Found (2026-11-24):** `planning.occurrences()` ignored `Activity.status` (CANCELLED) and the exceptions, so a cancelled course blocked its room and a moved occurrence blocked its old time.
- **Answer (user, 2026-11-24):** confirmed the proposed answer: a cancelled occurrence does not block; a moved occurrence blocks its new time instead of its old one.
- **Implemented (2026-11-24):** the shared helper (`planning.occurrences`) now drops CANCELLED activities and cancelled occurrences, and applies moves by new date and new time, found from either date. The timetable, the free-room search and the booking check all use it. Existing test `test_free_now_reports_the_searched_window` changed its expected `free_until` from 16:00 to 21:10 (the cancelled course no longer blocks); named in the AI log.
- **Still open:** a move to another room (`new_classroom_id`) is not handled: see Q-018.
- **Who answers:** the user

## Q-018 · Does a move of an occurrence to another room need to block that room?
- **Status:** answered
- **Found (2026-11-24):** `ActivityException.new_classroom_id` exists, but `planning.occurrences()` ignores it. A course moved to another room still shows in its old room, and its new room is not blocked.
- **Answer (user, 2026-12-02):** yes, a moved occurrence blocks its new room.
- **Implemented (found in the code, 2026-12-02):** a professor's move (D-026, `moves.write_move`) cancels the original occurrence and creates a one-off activity in the new room, date and time. That one-off blocks the new room in the room view, the free-room search and the booking check, and the vacated slot is free (`backend/tests/test_professor_move.py`, `test_the_vacated_slot_is_free_for_the_timetable_and_the_room_search`). The `new_classroom_id` column on `activity_exceptions` is not used by that path.
- **Blocks:** nothing now.
- **Who answers:** the user

## Q-019 · Should Free now and the Move dialog use the hourly grid in an exam session?
- **Status:** answered
- **Found (2026-11-26):** in an exam session (D-027) the timetable grid and the Bookings page use whole hours, but `GET /api/classrooms/free` (C-003), the professor availability and the move endpoint (C-009) still accept only 90-minute modules, and the Free now page and the Move dialog show modules.
- **Note (user, 2026-11-26):** leave them as they are for now; Tasks 5 and 6 cover the timetable and the Bookings page only. Since 2026-11-27 a session uses half-hour steps (D-030).
- **Note (2026-11-27):** D-029 refuses moving a class into a session, so for the Move dialog this now concerns only moving an exam.
- **Answer (user, 2026-12-02):** they use the hourly grid, in half-hour steps. This applies only to exams: courses and other teaching activities cannot be moved into an exam session (D-029).
- **Evidence (2026-12-02):** exam scheduling (C-011, D-030) already takes any half-hour window in a session, and moving a class into a session is refused (D-029). Not checked: whether Free now (C-003) offers half-hour windows during a session. Any change there is a PROPOSAL on C-003.
- **Blocks:** nothing now.
- **Who answers:** the user

## Q-020 · May a professor move a class into an exam session?
- **Status:** answered
- **Found (2026-11-27):** D-029 refuses a move onto a holiday. A move onto an exam-session date is still accepted and creates a 90-minute class there, while weekly classes are hidden that day.
- **Blocks:** any exam-session rule for the move endpoint and the Move dialog (C-009).
- **Answer (user, 2026-11-27):** no: there are no classes in an exam session. Judged per faculty (D-029).
- **Who answers:** the user

## Q-021 · What does a replacement require when the current room has no known capacity?
- **Status:** answered
- **Answer (user, 2026-12-01):** requested seats first, else the seats of the room it was made in; when that room has none recorded, any room with a capacity of 1 or more.
- **Found (2026-12-01):** an activity or booking with no `required_seats` takes its current room's capacity (D-036), and some rooms have none.
- **Blocks:** nothing now.
- **Who answers:** the user
