# Decisions · Schedule and import

> Entries of `DECISIONS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../DECISIONS.md`](../DECISIONS.md).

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

## D-039 · ULBS's timetable for a group decides which classes it also attends
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-11-30
- **Rule:** The schedule import links a group or subgroup (ULBS levels 0 and 1) to every class that ULBS's timetable for it lists, besides its own entries, except classes of its own subgroups. Year formations are not asked, and no year or name is worked out. A group whose timetable cannot be read keeps its links and is reported. These added links are not part of a class's identity (D-032). Admin-edited classes are not written; the groups they miss are reported.
- **Why:** Courses shared by a year are registered to the year formation, so a subgroup's timetable showed only its labs. The weekly schedule also holds entries that ULBS's own subgroup timetable leaves out and that a student of ISM_31/1 confirmed are wrong. The user chose the subgroup's timetable as the answer (2026-11-30).
- **Rejected:** following ULBS's parent links to the year (shows the wrong entries); a naming rule; separate attendance tables (a migration for the same view).
- **Evidence:** etl/schedule/download.py (fetch_formation_classes), etl/schedule/loader.py (Attendance), etl/schedule/tests/test_formation_classes.py
- **Source:** user (2026-11-30) · confidence high
