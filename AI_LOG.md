# AI log

A record of the prompts that changed this repo: which tool was used, what was asked,
what came back, and what was done with it. Newest first.

Only prompts that did something are logged. Questions and clarification requests are not.
Each entry follows the same shape:

```

## 2026-12-03 · The placeholder Changes page is removed
Tool: Claude Code, claude-sonnet-5-5
What I asked: remove the Changes page entirely, on a separate branch, make sure the tests are updated, then come back and update the docs.
What I got: the page `frontend/pages/student/changes.html`, its nginx route `/changes`, its link in the header menu and in the footer, its dictionary keys in both languages (`nav.changes`, all `changes.*`, and `status.moved` and `status.roomOnly`, which only it used) and its `DS-unispace-changes` registry entry are gone; the structure map in `ARCHITECTURE.md` and the footer mock no longer list it. A signed-in user who opens `/changes` now gets the 404 page. Tests: the header and footer unit tests no longer expect the Changes link (two assertions updated on purpose, both named in the report), and a new e2e test checks that the link is gone and `/changes` answers 404. The missing change history is recorded as the open question Q-024.
What I did with it: a nginx config change only takes effect after nginx reloads (the deploy does not reload it); until then a production server still maps `/changes` to a file that no longer exists, which also ends in a 404.

## 2026-12-02 · The home page shows real information for each role
Tool: Claude Code, claude-sonnet-5-5
What I asked: remove the placeholders from the frontend, above all the main page, and show what is useful at first glance for each role: the pending booking requests for an admin, the last 5 requests for professors and students, and anything else useful. You confirmed the blocks per role, asked to keep "How a booking works", and said the admin does not get a "latest changes" line.
What I got: the home page no longer has any hand-typed sample (the four sample numbers, the three made-up rooms, the made-up day and announcements, and the out-of-date "Coming soon" block). A new `home.js` fills it from endpoints that already exist, so no backend change. A student sees today's classes of the saved group (next one marked), the last 5 booking requests with their status, three free rooms and the latest announcements; a professor the same with their own classes; a student organization the last 5 requests and the free rooms; an admin three real numbers (pending requests, rooms free now, rooms you can book), the 5 oldest pending requests with who asked, free rooms and announcements. Each block has its own loading, empty and error text. Removed: the `sample-badge` and `placeholder-card` styles and the dictionary keys nothing uses any more (`home.heroTitle`, `home.heroLead`, `home.statBookings`, `home.statBumps`, `home.weekTitle`, `home.soon*`, `common.sampleBadge`, `common.room`, `common.lab`, `status.freeAt`, `status.changed`); `home.statRooms` now reads "rooms you can book". 37 new keys in both languages. Tests: 36 unit tests (coverage stays 100%; the page asks for no free room outside the booking hours, which the backend answers with a 400 that the browser logs as an error) and 7 e2e tests (the smoke test now expects each role's own heading), with light and dark screenshots for a student and an admin.
What I did with it: mock confirmed first, then built; all suites pass.


## 2026-12-03 · The README is brought up to date
Tool: Claude Code, claude-sonnet-5-5
What I asked: update the README, which had fallen behind.
What I got: a rewritten `README.md` that matches `main`. It lists what works today by feature, the known gaps stated plainly (no history page for one-off changes, since the placeholder Changes page was removed, no bump response deadline, iCal not imported by hand into Google or Apple Calendar, 10 inventoried rooms), the stack and architecture, the real repository layout, how to run locally (admin sign-in, email and the data import), how to load the timetable with the ETL, the test commands (`test-all`, the ledger lint, the end-to-end suite, CI and the deploy), the roles and how each is given, the scheduling model, and the documentation map. Removed: the "work in progress" status, the general claim that pages hold sample data, and the roadmap of things already built. Checked against the code: the ports, the ETL commands, the sign-in rules (D-020, D-021, D-025), the email default and the CI jobs.
What I did with it: the home page is described as real data, since it reached `main` (PR #79) while this was being written. The Changes page is described as removed (it is removed on its own branch, `chore/remove-changes-page`).

## 2026-12-02 · A background picture on every page, and a new footer
Tool: Claude Code, claude-sonnet-5-5
What I asked: use `unispace_background.jpg` as the page background everywhere (landing page included) without touching the content or the cards; then replace the footer's "placeholder build" line with better content, the university name linking to the ULBS site, no contact info, and the language and theme toggles staying in the header.
What I got: `body` in `base.css` now paints the picture behind everything (cards, header and dialogs keep their own surface colours). In the dark theme it shows as is; in the light theme the page colour covers 90% of it so text outside cards stays readable (one new value, `--page-veil`, in `tokens.css`; `DESIGN.md` is not updated yet, since a token change is a proposal). The footer now has the logo and name, "Timetables and room booking for your faculty.", the university name linking to https://www.ulbsibiu.ro/ro/ (new tab), two link columns by role (Timetable; Rooms and bookings, plus Admin for admins) and "© year UniSpace". A signed-out visitor gets the brand and the university only. `buildFooter` now takes the user. Tests: the old footer unit test was replaced (its behaviour changed on purpose) with five new ones; four e2e tests and screenshots light and dark.
What I did with it: mock confirmed first, then built. `footer.note` and `footer.home` were removed from both dictionaries (no longer used); five new keys added in both languages.
Follow-up: you chose to keep `--page-veil`; it is now in `DESIGN.md` (token row and a Page background section). I measured the contrast on the picture's brightest 1% of pixels: text 12.4:1 light / 8.6:1 dark, muted 5.2:1 / 4.7:1, links 4.8:1 / 5.8:1, all at least 4.5:1.

## 2026-12-02 · "My schedule" tab for students
Tool: Claude Code, claude-sonnet-5-5
What I asked: give a student a "My schedule" tab like the professor's, showing the timetable of the group saved at first login, with no faculty or group to pick.
What I got: the tab now shows for students. It loads the week of the saved group (the existing `GET /api/schedule`), hides the filters and the move buttons, says "Showing group X · Faculty", and keeps the week arrows, the calendar banner and the announcements notice. A student with no saved group is pointed to Profile. `?mode=mine` opens it for students and professors; admins and student organizations do not get it. I also fixed a gap found on the way: switching tabs while a week was loading let the old answer draw its grid (`setMode` now drops it), which the professor view had too. Tests: 17 new unit tests, 5 e2e tests, screenshots light and dark. Two tests in `timetable-my-schedule.test.js` that used a student as the example of "no tab" now use a student organization and an admin, since a student has the tab now.
What I did with it: mock confirmed first, then built; all suites pass, frontend coverage 100%.
Follow-up: the e2e smoke test `00-smoke.spec.ts` still said only a professor gets the tab, so it failed for the student; I updated that one assertion to "a professor and a student". The full e2e run passes (59 tests).

## 2026-12-02 · The ledger files are split by topic
Tool: Claude Code, claude-sonnet-5-5
What I asked: the decisions, contracts and questions files were over the 150-line limit the lint warns about; you asked me to split them with the topic grouping I proposed.
What I got: 37 decisions in 6 topic files, 14 contracts in 4 and 21 answered questions in 4, under `docs/agents/decisions/`, `contracts/` and `questions/`. The main files now hold only the index, grouped by topic (about 55 lines each); the two open questions (Q-022, Q-023) stay in `OPEN-QUESTIONS.md`. A script checked that all 74 entries are byte-for-byte unchanged, so every ID, status and Confirmed date is kept. The lint passes with no size warning. `PATTERNS.md` (137 lines) is not split yet.

## 2026-12-02 · The ledger: confirmations, three answered questions, two new questions
Tool: Claude Code, claude-sonnet-5-5
What I asked: I listed what the ledger needed (entries without a Confirmed date, two decisions still `proposed`, three open questions, missing candidate patterns). You approved the decisions and contracts and answered Q-014, Q-018 and Q-019.
What I got: Confirmed dates on D-003, D-012, D-020, D-036, D-039, D-040, C-003, C-007, C-010 and C-013; D-009 and D-010 promoted from `proposed` to `approved` (the code already followed them) and confirmed. Q-014 answered: the admin blocks whole days for holidays and breaks (no partial days at faculty or university level); an official faculty event is a separate thing, an admin's room booking of any length, limited only by availability. Q-018 answered: a moved occurrence blocks its new room, and I found it already implemented (a move creates a one-off activity in the new room). Q-019 answered: half-hour steps apply to exams only. New open questions Q-022 (announcements for groups whose classes a student attends) and Q-023 (an email when an exam is scheduled), and candidate patterns PATTERN-013 and PATTERN-014.

## 2026-12-03 · Profile page for students, no Settings for anyone else
Tool: Claude Code, claude-sonnet-5-5
What I asked: remove the Settings page for every role except students; for them it becomes a Profile page, in the same place in the profile menu, where they edit their faculty and group. I approved the plan and confirmed the page mock.
What I got: the Settings placeholder and its texts are gone. A Profile page at `/profile` (students only) shows the account and a faculty and group form, saved with the existing `PUT /api/me/study-profile` (no backend change). The profile menu shows "Profile" for students and nothing for the other roles; anyone else who opens `/profile` is sent to the home page, and `/settings` redirects to `/profile`. The Calendar message that said "Settings" now says "Profile". Unit tests, an e2e spec and screenshots. The first-sign-in dialog is unchanged and its choose-faculty-then-group logic is not shared with the page (the dialog code is tied to its own markup).

## 2026-12-02 · Two low-severity review findings on PR #68
Tool: Claude Code, claude-sonnet-5-5
What I asked: resolve the two low-severity problems the PR review found (the kind chips filtered only the newest 200 announcements in the browser; a title with a line break made every announcement email fail silently).
What I got: the kind chip now asks the server (`kind=`) and reloads the list; the title validator rejects control characters (422), and the SMTP sender flattens line breaks in any subject. Tests first: a backend test for the title, an email-service test for the subject, a frontend test for the `kind` request. One existing test, "filters by kind and back to all", was updated because the server now does the filtering; it asserts the same result.

## 2026-12-03 · The ledger lint runs in the GitHub workflow
Tool: Claude Code, claude-sonnet-5-5
What I asked: add the ledger lint to the GitHub workflows, first on the profile branch, then moved to the announcements branch.
What I got: a `Ledger Lint` job in `.github/workflows/tests.yml` that runs `python3 docs/agents/tools/ledger-lint.py` (check only, no `--fix`) on every push and pull request. I checked that it exits 1 on a broken index line and 0 on the clean ledger. The size warnings it prints do not fail it.

## 2026-12-03 · Announcements
Tool: Claude Code, claude-sonnet-5-5
What I asked: plan and build announcements. I answered questions first (professors post for their subject and some of its groups; an announcement is also made on its own when a class is moved or an exam is scheduled, and only the people affected see it; text with a kind and an optional date; a student sees their group's, a professor their subjects', an admin all; one email on posting, a marker in the timetable, the author can delete), then approved the plan, C-014 and D-041, and confirmed the page mock.
What I got: `announcements` and `announcement_groups` (migration), `app/announcements.py` with the single visibility query, `/api/announcements` (list, post, delete), a bilingual email to the students of the groups, the two automatic announcements (they never fail the move or the exam), the Announcements page (moved from `pages/professor/` to `pages/shared/`, with the post form for professors and admins and a delete with confirmation), a notice above the timetable grid for announcements dated in the shown week, RO and EN texts, backend and frontend unit tests, an end-to-end spec with screenshots. Observation: scheduling an exam still emails nobody (it did not before either).

## 2026-12-03 · Professors can download and subscribe to their own timetable
Tool: Claude Code, claude-sonnet-5-5
What I asked: can a professor also download or subscribe to their schedule? Yes, on the same branch.
What I got: a professor's default calendar (download and feed) is the classes they teach (`Activity.professor_id`, as in C-009), with cancelled and moved classes applied and their own bookings included; a professor who is not in the ULBS list gets only their bookings. The page lets a professor download with no group, and its texts say "your classes (your group's, or the ones you teach)". C-013 changes and D-040 is extended; both lose their Confirmed line.

## 2026-12-03 · Calendar export and live feed for students
Tool: Claude Code, claude-sonnet-5-5
What I asked: students should export their timetable for a date range with their own room bookings, and subscribe to a live feed that reflects moved and cancelled classes: a personal token, the `.ics` generation, a download and a public feed endpoint, and an Export / Subscribe page in RO and EN. I answered questions first (cancelled classes are left out; the student's study formation is the default group; approved bookings only; the host comes from `APP_BASE_URL`), then confirmed the plan, the page mock, C-013 and D-040.
What I got: `users.ical_token` (migration), `app/ical.py` (the `icalendar` library, one event per class day from the existing `occurrences()`, Europe/Bucharest, stable UIDs), `routers/calendar.py` (download, token, regenerate, feed, and a semester endpoint the page needs for "Current semester"), a public nginx route for the feed (the `/api/` route required a login), the Calendar page with a Download tab and a Subscribe tab, RO and EN texts, unit tests (backend and frontend) and an end-to-end spec with screenshots. The old placeholder texts and the unused `placeholder.icsDownload` key were removed. No `teacher_id` filter (the repo stores a professor name), and a moved class is a one-off activity.

## 2026-12-03 · The room description under the timetable follows the language
Tool: Claude Code, claude-sonnet-5-5
What I asked: the room description under a room's timetable (seats, projector, board, access, equipment) should respect i18n if possible; push to main.
What I got: the labels, Yes/No and board names already followed the language (and are redrawn when it changes). What stayed Romanian were the access and equipment notes, which are free text (D-012). The three phrases the seeding script writes ("Mereu deschisă", "Cheia la portar", "N PC-uri") are now translated ("Always open", "Key from the porter", "N PCs"); any other note is shown as written. D-012 gets this exception and loses its Confirmed line. The admin table and editor still show the stored text.

## 2026-12-03 · The bump looks for a replacement room with the same boards
Tool: Claude Code, claude-sonnet-5-5
What I asked: make sure the bump's search for an automatic replacement room also takes the new criteria, board and projector, into account. I answered questions first: a replacement needs all the board kinds of the current room (AND), a room with unspecified boards is never offered when a board is required, and the requirement is stored like seats and projector.
What I got: the projector and seats were already respected (D-036); the board was missing. `activities.needs_boards` and `bookings.needs_boards` (migration), read in `bump_snapshot.py` (recorded value, else the current room's boards, "none" meaning no board), checked in the engine's room filter, written when an item is moved (so a move into a room with more boards does not raise what it needs later) and copied by a professor's move. D-036 is changed and loses its Confirmed line. Existing tests were not changed; their rooms have no boards, so nothing new is required of them.

## 2026-12-02 · A script that seeds room attributes
Tool: Claude Code, claude-sonnet-5-5
What I asked: a script that fills the projector, boards, access and equipment of rooms: the field-inventoried rooms (FIELD.json) from their data and marked verified; about 60 other rooms, at random from every faculty, with random specifications; never overwrite existing data. I answered questions first: capacity is never changed (for IE002, IE005, B1 and C1 the inventory capacities were edited to the ULBS API's 15, 30, 151, 151), no invented capacity for rooms without one, about 60 rooms spread over the faculties, dry run by default.
What I got: `backend/scripts/seed_room_attributes.py` (dry run, `--apply`, `--count`, `--seed`) on top of `backend/app/room_seed.py`. Fill-only: an existing value is kept and a difference is only reported. The inventory is matched by room name and faculty (unknown, duplicate or wrong-faculty entries are skipped and named). The inventory files moved to `backend/scripts/rooms_inventory.json` and `.md`. Random rooms are picked evenly per faculty from a seed, so a second run changes nothing more; they are not marked verified, so the app shows them as estimated data. Run on the dev database as a dry run only: 10 inventory rooms and 60 random rooms would change, nothing was written.
## 2026-12-02 · A red outline for the rooms inventoried on site
Tool: Claude Code, claude-sonnet-5-5
What I asked: on the Rooms page, the cards of the field-inventoried rooms get a little red outline, to tell them from the seeded or unseeded ones.
What I got: a card whose room is field-verified (`is_field_verified`, which the inventory seeding sets) gets the class `room-card--verified`: a thin outline in the danger text colour, so no new colour. In dark mode that token is a light salmon, so the outline reads pink rather than red there. The "Verified on site" badge is unchanged. Nothing is outlined until the seeding script has been applied, since no room is verified yet.

## 2026-12-02 · The room's characteristics on its timetable
Tool: Claude Code, claude-sonnet-5-5
What I asked: in the timetable filtered by room, list the room's capacity, access notes, equipment notes, projector and board types between the week buttons and the legend.
What I got: the description that already held the access notes (between the week buttons and the legend) now lists seats, projector, board types, access and equipment, read from `GET /api/classrooms` (no backend change). Anything not set reads "Unspecified"; no capacity reads "Unknown capacity". The admin hint of the equipment field said the notes were admins-only and not on Free now; it now says they show with the room's timetable (both languages). Test changed: the fixture of `timetable-calendar.test.js` gets the full room shape the API already sends.

## 2026-12-02 · Filter the rooms by board type
Tool: Claude Code, claude-sonnet-5-5
What I asked: add a board filter to Free now and Custom interval; with several kinds all must be present (AND); projector only filters when ticked; rooms that cannot be booked never appear; not four tickboxes.
What I got: `GET /api/classrooms/free` takes `board_types` (comma list; a room must have all of them; a room with no board never matches; unknown kind or `none` is 400), and the page has one "Board" row of three toggle chips (Whiteboard, Blackboard, Smartboard) beside the projector tickbox, used by both sections. Cards show the room's boards as tags. The projector filter and the bookable-only rule were already as asked and now have a test together with the board filter. Contract C-003 is changed and loses its Confirmed line. This branch now sits on top of the board-types branch (it needs `board_types`).

## 2026-12-02 · The Free now tab becomes Rooms, and closes outside 08:00–21:10
Tool: Claude Code, claude-sonnet-5-5
What I asked: rename the Free now tab to Rooms (same structure, same two sections, better labels), and stop listing rooms as free now at night: show a message that bookings cannot be made past 21:10.
What I got: the nav item, page title, eyebrow and heading are renamed (the address /rooms/free is unchanged; the two sections keep their names). Before 08:00 the page and `GET /api/classrooms/free` (no times) used to answer with the first module, which is why rooms showed at 00:49; now both refuse outside the booking hours, and the page shows one message for night and evening. A break between modules still shows the next module. Key `free.afterLast` is replaced by `free.closed`; `nav.freeNow` by `nav.rooms`.

## 2026-12-02 · A room can have several kinds of board
Tool: Claude Code, claude-sonnet-5-5
What I asked: the admin could not mark a room as not bookable when editing it; and an admin must be able to pick more than one board type, as some classes have several.
What I got: a room's board is now a list (`board_types`): a migration turns the old single value into a one-item list, the admin PATCH takes a list (each kind once, `none` only alone, an empty list is unspecified), and the Rooms editor shows checkboxes instead of a select. Contract C-007 is changed and loses its Confirmed line. The "not bookable" tickbox: its code, the PATCH and the Playwright test that unticks it all work, so I could not reproduce the fault; I asked the admin what they saw.

## 2026-12-01 · A subgroup's timetable shows only its labs again
Tool: Claude Code, claude-sonnet-5-5
What I asked: after a fresh import the timetable filtered by subgroup shows only the labs; find the cause and a solution.
What I got: the fix (a subgroup attends the classes ULBS's own timetable for it lists) was only on the unmerged branch feat/subgroup-timetable, so an import run from main did not make the links. Its two commits are brought onto main's line; its decision takes the next free ID, D-039 (D-035 is now the priority levels), and loses its Confirmed line. The new group-timetable address also follows `ULBS_SCHEDULE_URL`.
Tests changed: none of the existing ones; the base-URL test now sets the variable in a fresh interpreter and checks all six addresses.
Result: `node scripts/test-all.mjs` passes (1539 tests, 4 checks). Not pushed; the import has not been run with it on the VM.

## 2026-12-01 · Remove the placeholder rooms pages
Tool: Claude Code, claude-sonnet-5-5
What I asked: remove the rooms page, a placeholder (approved plan: the rooms list and the room detail page; Free now and the admin Rooms tab stay; the home page's sample cards link to Free now).
What I got: the two pages, their nginx routes, the Rooms nav link, 35 dictionary keys only they used, and their registry entries are gone; `/rooms/` and `/rooms/detail` give the 404 page. D-012's evidence path was fixed and lost its Confirmed line.
Tests changed: header.test.js: the navigation list no longer has "Rooms", and "marks the page the visitor is on" uses /rooms/free; one new end-to-end test in 00-smoke.
Result: see the commit.

## 2026-12-01 · A setting for the timetable site's address
Tool: Claude Code, claude-sonnet-5-5
What I asked: make the address of the timetable site (schedule.ulbsibiu.ro) a setting, because the Azure server cannot reach it and the user routes it through a relay, with `host.docker.internal` reachable from the backend.
What I got: `ULBS_SCHEDULE_URL` (empty means the university's own site; spaces and a trailing slash are removed) read once in `etl/common.py` and used by the five URLs of the import; documented in `.env.example`. `extra_hosts` was already in docker-compose.prod.yml, so it was not added again.
Tests changed: none of the existing ones; seven new in etl/tests/test_schedule_base_url.py.
Result: `node scripts/test-all.mjs` passes (1530 tests, 4 checks). Nothing was pushed or deployed; whether the relay works was not tested.

## 2026-12-01 · Drop the schema of replaced designs
Tool: Claude Code, claude-sonnet-5-5
What I asked: find the tables and columns left over from features that changed, remove them, check nothing broke, and push to main.
What I got: revision c4f7a1e9d205 drops the old `invitations` table and `activities.group_id`, `alt_classroom_id`, `alt_start_datetime`, `alt_end_datetime`, `bumped_date`, `bump_decision_deadline`; the models, the schedule loader and the demo seeder follow. `rule_change_requests` is kept (decided, not built yet).
Tests changed: test_models (table set, relationships; one new test), four tests of test_auth no longer write the old invitations table and three of them are renamed, three tests of etl test_loader check `groups` instead of the single group.
Result: see the commit; the migration was rehearsed on a temporary copy of the data with no row lost.

## 2026-12-01 · More end-to-end journeys
Tool: Claude Code, claude-sonnet-5-5
What I asked: cover the other sensible functionality with end-to-end tests, both lists that were proposed.
What I got: 22 more tests (five more spec files and a wider smoke test), four more seed scenarios and a booking form helper. No app code changed.
Tests changed: none of the existing assertions.
Result: `npm run test:e2e` passed 41 of 41, three runs in a row with no retries; `node scripts/test-all.mjs` passes (1522 tests, 4 checks). The CI job has not been run.

## 2026-12-01 · Slow down headed end-to-end runs
Tool: Claude Code, claude-sonnet-5-5
What I asked: a headed run opens a window per test and goes too fast to follow.
What I got: headed runs wait 800 ms before each action and hold the last screen for 3 s; `E2E_SLOWMO` changes the delay. One window per test is kept, for isolation.
Tests changed: none.
Result: `npm run test:e2e` 19 of 19; the bookings spec headed took 25 s instead of 7 s; `node scripts/test-all.mjs` passes (1522 tests, 4 checks).

## 2026-12-01 · Playwright end-to-end tests (issue #48)
Tool: Claude Code, claude-sonnet-5-5
What I asked: a deterministic Playwright suite for the critical journeys, on its own test database, in seven tasks; then approved the plan.
What I got: `docker-compose.e2e.yml`, `backend/scripts/seed_e2e.py`, `E2E_MODE` (console email only), `e2e/` with six spec files (19 tests), a CI job, D-038 and a candidate pattern.
Tests changed: none of the existing ones.
Result: `npm run test:e2e` passed 19 of 19, three runs in a row with no retries; `node scripts/test-all.mjs` passes. The headed and UI modes and the CI job have not been run.

## 2026-12-01 · Cancel buttons for bookings and exams
Tool: Claude Code, claude-sonnet-5-5
What I asked: approved the mock for cancelling an approved booking and an exam.
What I got: a confirm step in the booking's row and in the exam's details dialog; the corrected hint; screenshots, with the bump ones retaken for the new wording.
Tests changed: the Bookings list test now expects a Cancel button on a future approved booking.
Result: `node scripts/test-all.mjs`: all suites pass (1505 tests, 4 checks); `docker compose config` and `docker compose build backend` pass; screens looked at with stubbed data, not against the real backend.

## 2026-12-01 · Open items: cancellations (API), translated refusals, small wording fixes
Tool: Claude Code, claude-sonnet-5-5
What I asked: repair the nine open items; only the professor's own future exams can be cancelled, the owner gets a cancellation email, and no merge before my own test.
What I got: owners can cancel approved bookings and professors their exams through the API, with emails; refusals and busy reasons are shown in the selected language; the exam room label, the preview's English back button and the no-room message are fixed. The two cancel screens wait for a confirmed mock.
Tests changed: the student's approved booking can now be cancelled (renamed, expects 200); the exam dialog's no-room text; `test_i18n.py` reads the `refusal` keys.
Result: `node scripts/test-all.mjs`: all suites pass (1493 tests, 4 checks).

## 2026-12-01 · Priority bump, task 6: preview and confirmation screens
Tool: Claude Code, claude-sonnet-5-5
What I asked: show a bump preview in the move, exam and booking screens, with confirmation disabled and a reason when the slot cannot be used, in Romanian and English; approved listing bumpable rooms, enabling the professor's own class times, and the preview on the admin's approval.
What I got: `bumpable_classrooms` in both availability answers (C-009, C-011); `js/bump-preview.js` and its stylesheet, used by the two dialogs, the booking form and the pending requests; the dictionary texts; screenshots under `docs/design/screens/`.
Tests changed: `test_i18n.py` also reads keys of the `bump` namespace; no assertion changed.
Result: `node scripts/test-all.mjs`: all suites pass (1458 tests, 4 checks); `docker compose config` and `docker compose build backend` pass; screens looked at in headless Chrome with stubbed data, not against the real backend.

## 2026-12-01 · Priority bump, task 5: preview and confirm endpoints
Tool: Claude Code, claude-sonnet-5-5
What I asked: a dry-run preview and an `allow_bump` flag on the move, exam and high-priority booking endpoints, with API tests; approved a `plan_token`, bumping on exam moves, organization requests over student bookings, and rejecting overlapping pending requests.
What I got: `app/bump_api.py`; `dry_run`, `allow_bump` and `plan_token` on the four endpoints; contract changes C-005, C-006, C-009, C-011; D-026 rule 4 amended and D-037 updated. No screen sends the new fields yet.
Tests changed: `test_a_busy_professor_is_409` (move) became `test_a_class_may_move_beside_the_professors_own_class`, which expects 200 (D-037 rule 2).
Result: `node scripts/test-all.mjs`: all suites pass (1416 tests, 4 checks); `docker compose config` and `docker compose build backend` pass.

## 2026-12-01 · Priority bump, task 4: email notifications
Tool: Claude Code, claude-sonnet-5-5
What I asked: email the owners of moved, cancelled and rejected bookings and the students of moved activities after a commit, log failures without undoing it, and test every recipient group; approved turning student emails on for professor moves now, in both languages.
What I got: four messages in `email_service.py`; `app/bump_emails.py`; `execute_bump_plan` queues after the commit; the professor's move endpoint emails the students (C-009 change line).
Tests changed: `test_bump_commit.py` calls pass the new `background_tasks` argument; no assertion changed.
Result: `node scripts/test-all.mjs`: all suites pass (1394 tests, 4 checks); `docker compose config` and `docker compose build backend` pass. No real email was sent by the tests.

## 2026-12-01 · Priority bump, task 3: atomic commit and automatic notes
Tool: Claude Code, claude-sonnet-5-5
What I asked: commit a bump plan in one transaction with locking and re-validation, reject overlapping pending requests, cancel student bookings with no slot, and test atomicity; automatic notes only in the language chosen with the toggle (C-005 change approved).
What I got: `app/bump_commit.py`; the four initiator writes split from their commits; `bookings.system_reason` (migration `b8d3e6f1a4c9`) shown by the Bookings page from the dictionaries; `Placement.booking_id` so an approval does not reject itself. No endpoint calls the commit yet.
Result: `node scripts/test-all.mjs`: all suites pass (1386 tests, 4 checks) after formatting three frontend files; `docker compose config` and `docker compose build backend` pass; two racing commits checked on a temporary database; Bookings page looked at in headless Chrome, RO and EN, with stubbed data. No existing test changed.

## 2026-12-01 · Priority bump, task 2: dry-run resolution engine
Tool: Claude Code, claude-sonnet-5-5
What I asked: a service that plans a bump without committing it (moves, cancellations, pending rejections, blocking reason), with the approved search order and tests; then answered the three plan questions.
What I got: `app/bump_engine.py` (pure search) and `app/bump_snapshot.py` (database to snapshot), with tests written first; D-037 added, Q-021 answered, ARCHITECTURE updated. Nothing calls the engine yet.
Result: `node scripts/test-all.mjs`: all suites pass (1371 tests, 4 checks); `docker compose config` and `docker compose build backend` pass. No existing test changed.

## 2026-12-01 · Priority bump, task 1: priority levels and room requirements
Tool: Claude Code, claude-sonnet-5-5
What I asked: align the priority columns to the five levels, add the seat and projector requirements where missing, and test priority order and room eligibility; then approved the plan and its two proposals.
What I got: `OFFICIAL_FACULTY` renamed to `FACULTY_EVENT`; `bookings.priority` set from the owner's role; `required_seats` and `needs_projector` on bookings and activities (migration `a2f7c9e4b1d8`); `app/room_eligibility.py`; D-007 superseded by D-035, D-036 added, Q-021 opened.
Tests changed to the new behaviour (named as required): `test_models.py::test_all_tables_and_enums_registered` (uses the new name `FACULTY_EVENT`).
Result: `node scripts/test-all.mjs`: all suites pass (1322 tests, 4 checks); `docker compose config` and `docker compose build backend` pass. Upgrade, downgrade and backfill checked by hand on a throwaway database.

## 2026-11-30 · One colour for the classes of the schedule
Tool: Claude Code, claude-sonnet-5-5
What I asked: give every activity from the schedule, moved ones too, the same colour, named "didactic activity" in the legend; bookings and exams get their own colours. Then approved the mock.
What I got: courses, seminars and labs share one block colour; the legend is Didactic activity, Exam, Booking (ro and en); the block text still names the kind. No existing test changed.
Result: `node scripts/test-all.mjs` on a throwaway database: all suites pass (1305 tests, 4 checks).

## 2026-11-30 · A subgroup's timetable missed the courses shared with its year
Tool: Claude Code, claude-sonnet-5-5
What I asked: make a student who filters by their subgroup see a complete and exact timetable, in the simplest way.
What I got: the import reads ULBS's timetable for each group and subgroup and links it to those classes (D-039); no database change. The year-inheritance item left `REJECTED.md`. Rehearsed on a copy of the database: all 751 groups match, nothing replaced, `ISM_31/1` complete without the wrong Limbaje formale entries; conflicts waiting rose from 256 to 661.
Result: `node scripts/test-all.mjs` on a throwaway database: all suites pass.

## 2026-11-30 · Room timetable hid other faculties' classes
Tool: Claude Code, claude-sonnet-5-5
What I asked: why filtering by faculty and group hides the Monday courses of `ISM_31/1` in room C1; then, approved the proposed change to the room view, and decided that a subgroup does not show its year's courses.
What I got: the group view is as intended (those courses are linked to the year formations); the room view now draws the weekly classes of every planning unit; C-003 updated; the year inheritance recorded in `REJECTED.md`.
Tests changed to the new behaviour (named as required), in `test_timetable_api.py`: `test_room_timetable_shows_only_the_selected_faculty_unit` (now `test_room_timetable_shows_every_faculty_unit`), `test_without_a_faculty_the_most_used_unit_is_shown` (now `test_room_timetable_without_a_faculty_shows_every_unit`), `test_a_faculty_without_a_unit_for_the_week_shows_no_week_number` (the room's weekly class is now shown).
Result: `node scripts/test-all.mjs` on a throwaway database: all suites pass (1301 tests, 4 checks).

## 2026-11-30 · PR #43: issue, three review findings, rebase onto main
Tool: Claude Code, claude-sonnet-5-5
What I asked: create an issue for PR #43, resolve the three review findings (far-future date stalls the import; conflict rows without room and times; conflict list hidden during and after a failed run) and ensure it merges cleanly with main.
What I got: issue #45; weekly classes are expanded only over their unit's days; each side shows its room and times; the conflict list is a section of its own, read after every run; the commit replayed onto main, with the conflicts in `AI_LOG.md`, `docs/agents/DECISIONS.md`, `etl/schedule/cli.py` and `etl/tests/test_command_line_runs.py` resolved; the command line records the conflict check as a step.
Tests changed to the new behaviour (named as required): `admin-import.test.js` (the conflict row text now has room and times); `test_command_line_runs.py` (`test_a_schedule_run_records_each_step` expects the `clashes` step).
Result: `node scripts/test-all.mjs` on a throwaway database: all suites pass.

## 2026-11-30 · PR #42: run step on the command line, a finished run shown as failed, conflicts
Tool: Claude Code, claude-sonnet-5-5
What I asked: resolve the two review findings on PR #42, then resolve its merge conflicts.
What I got: the command lines record each step as the panel does; `state()` reads the run again before calling it failed; the three commits replayed onto the clean tip of #41, with the conflicts in `AI_LOG.md` and `docs/agents/DECISIONS.md` resolved.
Tests changed (named as required): `etl/tests/test_command_line_runs.py` (three stand-ins take the new `step` argument; assertions unchanged).
Result: `node scripts/test-all.mjs` on a throwaway database: all suites pass.

## 2026-11-30 · PR #41: merge conflicts
Tool: Claude Code, claude-sonnet-5-5
What I asked: fix the merge conflicts for #41.
What I got: the four commits replayed onto main after #40 was merged; the conflicts in `AI_LOG.md` and `etl/schedule/tests/test_loader_db.py` resolved by keeping both sides.
Result: `node scripts/test-all.mjs` on a throwaway database: 1220 tests and 4 checks pass.

## 2026-11-30 · PR #40: issue, rebase onto main
Tool: Claude Code, claude-sonnet-5-5
What I asked: create an issue for PR #40, tie them, rebase the PR's branch onto main and push.
What I got: the branch replayed onto main after #39 was merged; the conflicts in `AI_LOG.md` and `docs/agents/DECISIONS.md` resolved by keeping both entries.
Result: `node scripts/test-all.mjs` on a throwaway database: 1204 tests and 4 checks pass.

## 2026-11-30 · Review findings on PR #39: subject names, double booking, moving exams
Tool: Claude Code, claude-sonnet-5-5
What I asked: fix three findings of the review of PR #39. Answers: name imported classes by their real subjects, joined for a mixed slot; an exam moves only within a session.
What I got: the loader names classes by subject (D-034); one schedule lock taken by exam scheduling, moves, booking creation and approval; an exam move is refused outside its groups' exam session, and the move dialog says so (D-029); contracts C-009 and C-011 and PATTERN-010.
Tests changed (named as required): `test_loader.py` (`test_merged_row_is_a_didactic_activity_of_priority_five` renamed to `test_merged_row_has_priority_five_and_one_type`, expects the subject name); `test_loader_db.py` (`test_first_load_stores_one_row_per_slot_and_the_capacity_rule` expects subject names); `test_calendar_checks.py` (the exam moved within a session now has a group); `test_professor_move.py` (the one-off move test sets up an exam session; assertions unchanged).
Result: see the pull request.

## 2026-11-29 · Import conflict list (D-033)
Tool: Claude Code, claude-sonnet-5-5
What I asked: "do not show the accepted conflicts; go ahead with the mock", building the approved second pull request.
What I got: the check for room, professor and group overlaps, a migration for `import_conflicts`, two admin endpoints, the list with filters and bulk accept in Romanian and English, D-033 and C-012.
Tests changed to the new behaviour (named as required): `backend/tests/test_data_import.py` (the four `find_clashes` tests and their fixture are removed; their scenarios are in `test_conflicts.py` against the conflict list; the run reports a conflict count); `backend/tests/test_models.py` (adds `import_conflicts`); `etl/tests/test_command_line_runs.py` (the check is stood in); `frontend/tests/unit/admin-import.test.js` (the clashes table tests are replaced by conflict list tests).
Result: backend, ETL and frontend tests pass; on a copy of the development database the check found 256 conflicts in about a second.

## 2026-11-29 · Import safety, admin screen (D-032)
Tool: Claude Code, claude-sonnet-5-5
What I asked: "go ahead" after the screen mock was shown for confirmation.
What I got: the Data import tab shows held faculties with confirmation, the new counts, moves, people and groups to check, skipped entries, and "another import is running"; texts in Romanian and English.
Tests changed to the new behaviour (named as required): `frontend/tests/unit/admin-import.test.js` (sample result has the new fields; the count-line assertions expect the new combined lines).
Result: all frontend checks pass; screen looked at in headless Chrome with made-up data.

## 2026-11-29 · Import safety, backend (D-032)
Tool: Claude Code, claude-sonnet-5-5
What I asked: build the approved plan, first pull request: class identity, 10% guard, email and removal reports, one run at a time, a record of each run, full reporting. Approved with both recommendations (a held faculty is left unchanged; a professor with an account keeps the stored email).
What I got: the backend and command lines, a migration for `import_runs`, D-032 and C-012. The admin screen waits for the mock to be confirmed.
Tests changed to the new behaviour (named as required): `backend/tests/test_data_import.py` (the run record is stood in; stand-ins take the new arguments; `test_a_run_does_the_schedule_then_the_professors` expects the new counts, items and the `no_unit` problem); `backend/tests/test_models.py::test_all_tables_and_enums_registered` (adds `import_runs`); `etl/schedule/tests/test_loader_db.py` (its helper allows the faculty, so the 10% guard does not apply there); `etl/schedule/tests/test_loader_run.py` (stand-ins take the new arguments).
Result: backend and ETL tests pass on a throwaway database; a real import on a copy of the development database changed nothing (0 classes replaced).

## 2026-11-29 · Professor command line loads only fresh files; database repaired
Tool: Claude Code, claude-sonnet-5-5
What I asked: go ahead with the three proposals: repair the development database after the stale load, publish the fixes, and make the professor load download first. The six audit decisions were approved too.
What I got: the database was backed up inside the server and the same import as the panel button was run (42 classes restored, 52 cancelled; bookings, moves, manual rows and users unchanged). `etl.professors.cli` now stores only what the same run downloaded, and a faculty that was not downloaded makes the run partial.
Tests changed (named as required), in `etl/professors/tests/test_professors_cli_run.py`: `test_load_only_passes_the_faculty_and_does_not_extract` is replaced by `test_a_load_downloads_afresh_and_loads_only_that`; the stand-ins in `test_extract_then_load_prints_both_results` take the new arguments (assertions unchanged).
Result: `node scripts/test-all.mjs`: all suites pass.

## 2026-11-29 · Command-line import loads only fresh files; database errors hold no values
Tool: Claude Code, claude-sonnet-5-5
What I asked: after an audit of the import pipelines, start with the two gaps that need no decision: the command line must not load old files or a unit that is not current; database errors must not hold personal data and one bad record must fail alone.
What I got: `etl --step load` (and the full run) download into a temporary folder and load only that; `load_all` has no default folder; a unit that is not current is refused; database errors are reported by class and SQLSTATE; a professor record or id move the database refuses fails alone and is reported.
Incident: a new test, run before the fix, called the real loader and loaded the 22 November files into the development database (52 classes restored, 42 cancelled; nothing deleted). The test now only inspects the signature.
Result: `node scripts/test-all.mjs`: all suites pass. The real command line was run twice on a throwaway database: 6142 classes, then no change.

## 2026-11-27 · Admin data import that never deletes (D-031)
Tool: Claude Code, claude-sonnet-5-5
What I asked: an admin panel action that runs the schedule and professors pipelines; a rerun must update and not delete activities, bookings, moves or planning. Plan answers: cancel vanished classes; keep and list clashes; review the screen in the pull request.
What I got: the loader cancels and restores instead of deleting (an empty feed cancels nothing); `POST/GET /api/admin/data-import` running both pipelines in the background with a clash list; the "Data import" admin tab (RO and EN); the backend image now includes `etl/`; cancelled classes left out of the group and professor lists; mock, D-031, C-012.
Tests changed (named as required): `etl/schedule/tests/test_loader_db.py`: `test_rows_that_left_the_feed_are_deleted_unless_referenced` is now `..._are_cancelled_never_deleted` (both rows cancelled, none deleted), and `test_running_twice_creates_nothing_new` asserts `cancelled == 0` instead of `deleted == 0`.
Result: `node scripts/test-all.mjs`: all suites pass. Two real imports on a throwaway database: 6142 classes and 203 professors, the second run changed nothing. The screen was viewed in headless Chrome with a stubbed API.

## 2026-11-27 · Exam-session timetable in whole hours (D-030)
Tool: Claude Code, claude-sonnet-5-5
What I asked: exams stay bookable in half-hour steps, but the timetable in exam session mode should be displayed from hour to hour.
What I got: 14 whole-hour rows and whole-hour free slots in the exam-session grid; booking pickers and exam dialog unchanged.
Tests changed (named as required): `grid-hourly.test.js` (14 hour labels instead of 28 half hours; a new half-hour exam case) and `timetable-calendar.test.js` (14 rows instead of 28; a new partly-taken hour case).
Result: `node scripts/test-all.mjs`: all suites pass.

## 2026-11-27 · Schedule Exam flow and half-hour exam sessions (issue #38, D-030)
Tool: Claude Code, claude-sonnet-5-5
What I asked: merge PR #37, open an issue for the undelivered part, update main, create a branch for it and resolve it. Answers: exams end by 22:00; session bookings also in half hours; the groups' faculty decides the exam session; go straight to a pull request.
What I got: the three earlier exam commits brought onto main (their D-027 and C-010 are now D-030 and C-011); the per-faculty exam-session check; one half-hour rule for exams and bookings; the Schedule Exam dialog; half-hour grid and Bookings pickers; RO and EN texts; a mock and registry entry.
Tests changed (named as required): `test_academic_calendar_planning.py` (`test_validate_booking_times` cases), `test_bookings_academic_periods.py` (the accepted and refused session times), `test_calendar_checks.py` (the module times refused in a session are now 09:40-11:10), `test_professor_exams.py` (the world has an exam session; the busy-slot tests use one-offs; 22:00 cases), `test_i18n.py` (the `exam` namespace added to the key scan), `bookings-calendar.test.js`, `timetable-calendar.test.js`, `grid-hourly.test.js`, `modules-calendar.test.js` (28 half hours instead of 14 hours, and the new wording).
Result: `node scripts/test-all.mjs`: all suites pass. Browser check: headless Chrome with a stubbed API (dialog, room grid, Bookings). The signed-in stack was not checked.

## 2026-11-26 · Exam time grid (D-027) and the ledger update (backend)
Tool: Claude Code, claude-haiku-5-5
What I asked: the proposal approved: exams on a 30-minute grid (start :00 or :30; length a multiple of 30 minutes, at least 1 hour; 08:00 to 21:30); courses, moves and bookings stay on modules. The interval endpoint is approved too.
What I got:
- `backend/app/exams.py`: `exam_window` replaces the module rule for exams (the module check `booking_window` is no longer used by exams).
- Ledger: D-027 (approved, confirmed 2026-11-26 by the user); C-010 rule and shape updated (times rule; the interval endpoint added); a change line records D-027.
Tests changed (named as required): `backend/tests/test_professor_exams.py`: `test_bad_input_is_400_and_saves_nothing` lost its module-based cases (08:30-10:00 is now valid) and gained the grid cases (08:15, 45 minutes, 30 minutes, 07:30 start, end 21:40, end before start). New test `test_any_half_hour_start_and_length_of_an_hour_or_more_is_accepted` (five cases, 08:00-11:00, 08:30-10:00, 14:30-19:30, 08:00-09:30, 18:00-21:30).
Result: exam tests 28 passed; lint and types pass. Full suite and commit at the end of the session.
Not done: the frontend timetable grid still stops at 21:10 (exams can end at 21:30); the exam screen has no mock yet (DESIGN.md requires one before building it).

## 2026-11-26 · Arbitrary-interval availability for exams (backend)
Tool: Claude Code, claude-haiku-5-5
What I asked: the exam modal must check any start-end interval live (date, start, end, groups) and list free rooms. Exam times were answered as: 30-minute starts, duration a multiple of 30 minutes (at least 1 hour), 08:00 to 21:30; courses, moves and bookings stay on modules.
What I got: `GET /api/professors/me/availability/interval` (`backend/app/routers/professors.py`). `backend/app/availability.py`: the room and conflict logic moved into shared helpers (`_day_state`, `_reason`, `_free_rooms`); `day_availability` uses them unchanged in behaviour; `interval_availability` checks any interval by overlap, so a partial overlap blocks a room. Returns the module shape: start_time, end_time, available, conflict_reason, free_classrooms. End not after start: 400. Unknown group: 404.
Not done, waiting for approval: the exam time rules (30-minute grid, 1h minimum, 08:00-21:30) are NOT enforced yet. The existing exam endpoint still uses modules and refuses 08:00-11:00. The ledger change (C-010 and a new decision) is a PROPOSAL, sent to the user, not written to the ledger.
Tests: `backend/tests/test_professor_availability.py`, 9 new interval tests (written first, failed before the route existed). Professor tests: 90 passed. Not committed at the time of this entry.

## 2026-11-26 · Schedule exam: subjects and exam endpoints (backend, branch feature/professor-schedule-exam)
Tool: Claude Code, claude-haiku-5-5
What I asked: step 1 `GET /api/professors/me/subjects` and step 2 `POST /api/professors/me/exams`, as specified.
What I got: `backend/app/exams.py` (`professor_subjects`, `schedule_exam`); `backend/app/routers/professors.py` (both routes; the exam returns 201); tests in `backend/tests/test_professor_exams.py` (18, written before the code). Reused: `slot_clashes` (room, professor and every group, with reasons), `booking_window` (whole modules). Exam priority is `Priority.EXAM` and type `ActivityType.EXAM`, as in the existing enums.
Choices made where the spec was open (to confirm):
- Subject not taught by the professor, and a group not taught in that subject: 400 (the spec said 400/403).
- An unknown group id: refused as "not taught in this subject" (400), not 404.
- Subjects are grouped by exact activity name across all of the professor's units.
- Past dates are refused by date only, as for moves; a time earlier today is not refused.
Ledger: C-011 added (approved; the spec is the user's). Result: backend 330 tests, lint and types pass. Frontend not started (not asked for in these steps). Not committed at the time of this entry.

## 2026-11-27 · No class moves into an exam session (D-029)
Tool: Claude Code, claude-sonnet-5-5
What I asked: classes cannot be moved during an exam session, judged per faculty (some have 2 semesters and 2 sessions, others 4 modules and 4); also approved the two new messages.
What I got: the move endpoint and the Move dialog's availability refuse an exam session of the teaching faculty or the new room's faculty; an EXAM activity may still move within a session; D-029, C-009 and Q-020 updated.
Tests changed (named as required): none changed; five new cases in `backend/tests/test_calendar_checks.py`.
Result: `node scripts/test-all.mjs`: all suites pass.

## 2026-11-27 · No class moves onto a holiday, and the other PR #37 review findings (D-029)
Tool: Claude Code, claude-sonnet-5-5
What I asked: a professor should not be able to move a class onto a holiday; address that and the other issues mentioned.
What I got: the move endpoint refuses a holiday of the teaching faculty or the new room's faculty, and the Move dialog's modules say "Holiday." (review finding 8); approving a pending booking re-checks the calendar, with an RO and EN message on the admin page (9); a time with a time zone is a 422 (4); period saves take an advisory lock (5); a period ending 9999-12-31 no longer overflows (6); the admin calendar's messages follow a language switch (7).
Tests changed (named as required): none changed; new `backend/tests/test_calendar_checks.py` and new cases in `admin-bookings.test.js` and `admin-calendar.test.js`.
Result: `node scripts/test-all.mjs`: all suites pass, 1072 tests and 4 checks. No browser check (no layout change). The new admin message has no mock yet.

## 2026-11-26 · Academic calendar per faculty: screens (D-028)
Tool: Claude Code, claude-sonnet-5-5
What I asked: approved the updated mocks ("go for it"): build the per-faculty screens.
What I got: a faculty field and column on the admin calendar tab; `modules.js` picks periods by faculty; the timetable follows the room's, the selected or the professor's faculties, with one banner line per affected faculty in "Orarul meu"; the Bookings pickers follow the room's faculty; the banner's bottom spacing fixed after the browser check; RO and EN keys.
Tests changed (named as required), all in `admin-calendar.test.js`: "lists the periods with a type badge, the dates and the actions" (a Faculty column); "adds a period, shows a toast and loads the list again" (the body has `faculty_id`); "explains a %i answer and keeps the form open" for 409, and "asks before it deletes, and keeps the period on Keep" (the wording of the confirmed mock). New tests in the four calendar test files.
Result: `node scripts/test-all.mjs`: all suites pass. Browser check: headless Chrome with a stubbed API, admin tab and "Orarul meu", English light wide and Romanian dark narrow. The signed-in stack was not checked.

## 2026-11-26 · Academic calendar per faculty: backend (D-028)
Tool: Claude Code, claude-sonnet-5-5
What I asked: make the academic calendar configurable for each faculty, since the year structures differ. Answers given: all-faculties periods as the default with faculty overrides; a room booking follows the room's faculty; "Orarul meu" is per faculty; it goes into PR #37. Plan approved; D-027 superseded by D-028, C-009 and C-010 updated.
What I got: nullable `academic_periods.faculty_id` (revision `b7c1e2f9a4d3`); the lookup and overlap rule take a faculty; weekly courses follow their planning unit's faculty; bookings follow the room's faculty; the periods API takes and returns the faculty; `/me/timetable` returns `faculties`. 11 new tests in `test_academic_calendar_faculty.py`.
Tests changed (named as required): `test_academic_periods_api.py::test_an_admin_creates_lists_updates_and_deletes_a_period` (the period now has `faculty_id` and `faculty_name`). Also `conftest.py`: the `db` fixture removes academic periods inside its rolled-back transaction, because a period stored in the development database made 38 tests fail.
Result: `node scripts/test-all.mjs`: 1033 tests, 4 checks, all pass. The screens are not built yet: they wait for the updated mocks to be confirmed.

## 2026-11-26 · PR #37 review fixes: slots and times in mixed weeks, partial-week banner
Tool: Claude Code, claude-sonnet-5-5
What I asked: fix findings 1 and 3 of the PR #37 review (a mixed week offered hour slots on teaching days and the Bookings page silently changed the time; the banner spoke for the whole week), then commit.
What I got: free slots follow each day's type (`timetable.js`); a time from a link that the date does not offer leaves the pickers unchosen, with a note, and the form is not sent until both are chosen (`pages/bookings.js`, `bookings.html`); a partial week's banner names its days and holiday days are marked "Holiday" in the grid (`grid.js`, `timetable.css`); 4 new keys in `ro.js` and `en.js`.
Design note: the "Holiday" mark follows section 4 of the confirmed timetable mock. The partial-week banner texts and the Bookings note are not in a mock (DESIGN.md asks for one); flagged for confirmation.
Tests changed (named as required): `timetable-calendar.test.js` "offers every free hour of an exam-session week, but not on a holiday day" (Saturday 19 December is a teaching day: 5 * 14 + 8 slots, was 6 * 14); `bookings-page.test.js` "falls back to the first module when a link time is not a module boundary", now "chooses no module when ..." (the pickers stay empty, was the first module). 10 new tests.
Result: `node scripts/test-all.mjs`: 1022 tests, 4 checks, all pass. Browser check: headless Chrome on the real frontend files with a stubbed API, English, light and dark, 1280 and 500 px wide; Romanian and the signed-in stack not checked.

## 2026-11-26 · Academic calendar, Tasks 5 and 6: admin tab, adaptive timetable grid, "Sesiune" jump, hourly booking pickers
Tool: Claude Code, claude-sonnet-5-5
What I asked: (5) an "An universitar" / "Academic calendar" admin tab (table, type badges, create and edit form with date validation and a 409 message, delete, toasts, RO and EN); (6) the timetable reads `GET /api/academic-periods`: an exam-session week uses hourly rows 08:00 to 22:00 with a banner, a holiday week has a banner and no booking, a "Sesiune" chip jumps to the first week of the next exam session, and the booking pickers use whole hours in a session.
What I got: two draft mocks first (`DS-unispace-admin-calendar`, `DS-unispace-timetable-calendar`); the user said to reuse the existing timetable design, so the real page reuses the existing grid, chips, pill and notice. Code: `frontend/js/modules.js` (hours, `typeOnDate`, `weekInfo`, `nextExamSession`, `slotsFor`); `frontend/js/grid.js` (render option `hourly`, 84 rows) and `timetable.css` (`.tt-grid--hourly`); `frontend/js/pages/timetable.js` (periods, banner, chip, hourly free slots, no slots on a holiday day); `frontend/js/pages/bookings.js` and `bookings.html` (pickers and note by date, closed on a holiday); `frontend/js/pages/admin-calendar.js`, `admin/index.html` (new tab and panel), `admin-history.js` (shows the new panel); `frontend/js/api.js` and `types.d.ts`; 51 keys in `ro.js` and `en.js` (`acal.*`, `timetable.*`, `bookings.*`, `admin.tabCalendar`). C-010 consumers filled in; Q-019 added (Free now and the Move dialog still use modules; the user chose to leave them).
Mixed weeks: one grid per week, hourly if any day is an exam-session day; holiday days get no booking links; the server checks each booking by its date.
Tests changed: none of the existing ones. `backend/tests/test_i18n.py`: the key scan regex now also reads the `acal` prefix (a wider check, no assertion changed). New: `modules-calendar`, `grid-hourly`, `api-calendar`, `timetable-calendar`, `bookings-calendar`, `admin-calendar` (66 tests); the frontend 100% coverage gate holds.
Biome `lint:fix` also touched `frontend/js/move.js` (a `let` to `const`); I reverted that file, it is not part of this change.
Not done: no browser check and no screenshots (the pages are behind the sign-in and the earlier check needed a temporary user in the dev database); the Romanian layout and the small width are unchecked. The 409 message is generic (it does not name the clashing period) because the backend detail is English only.
Not committed at the time of this entry.

## 2026-11-26 · Academic calendar, Tasks 3 and 4: weekly activities follow the calendar; booking times follow the period type
Tool: Claude Code, claude-sonnet-5-5
What I asked: (3) suppress weekly activities on EXAM_SESSION and HOLIDAY dates in `occurrences()`, keep one-offs; (4) validate booking times by period type: modules (TEACHING), whole hours 08:00 to 22:00 (EXAM_SESSION), closed with 400 (HOLIDAY); tests for both.
What I got: `backend/app/planning.py`: `_weekly_suppressed_days` (one query per call) used by `_base_occurrences`, and `validate_booking_times(period_type, start, end)` (TEACHING delegates to the unchanged `booking_window`). `backend/app/routers/bookings.py` calls it with `get_period_type_for_date`. Room view, group view, professor schedule, free-room search and the booking clash check all read `occurrences()`, so they follow without other edits. Tests: `test_academic_calendar_planning.py` (occurrences, one-off blocking, `validate_booking_times` cases) and `test_bookings_academic_periods.py` (POST /api/bookings in all three period types, an exam blocking a 12:00 to 14:00 booking, an approved hourly booking blocking another).
Tests changed: none.
Not done on purpose (outside the two tasks): the free-room search (`/api/classrooms/free`), the move endpoint and `availability.py` still use the 90-minute modules even on exam-session dates; the timetable UI grid is unchanged. These need their own tasks and a C-003 / C-009 PROPOSAL.
Not committed at the time of this entry.

## 2026-11-26 · Academic calendar, Task 2: admin CRUD and the public read endpoint
Tool: Claude Code, claude-sonnet-5-5
What I asked: admin-only GET/POST/PUT/DELETE on `/api/admin/academic-periods` (400 inverted dates, 409 overlap, self excluded on update), a read-only `GET /api/academic-periods` for signed-in users, and tests for CRUD, 403, 400 and 409.
What I got: `backend/app/routers/academic_periods.py` (two routers, registered in `main.py`), reusing `require_admin`, `get_current_user` and `find_overlapping_period`; `backend/tests/test_academic_periods_api.py` (11 tests); contract C-010 in `docs/agents/CONTRACTS.md`. Inverted dates are checked in the handler so they answer 400, not FastAPI's 422.
Tests changed: none.
Result: `node scripts/test-all.mjs` run after the change (see the report). No frontend or visible text changed, so no i18n keys. Task 1 was committed first (656887b). Not committed at the time of this entry.

## 2026-11-26 · Academic calendar, Task 1: model, migration, period lookup
Tool: Claude Code, claude-sonnet-5-5
What I asked: add the `academic_periods` table (TEACHING, EXAM_SESSION, HOLIDAY), a lookup helper with a TEACHING default, and an overlap rule. Answers given: global periods; overlap checked by the helper only. Decision D-027 proposed and approved.
What I got: `backend/app/models/academic_period.py` and `AcademicPeriodType` in `enums.py`; migration `20261126_aa97baefd548_academic_periods.py` (upgrade, downgrade and re-upgrade checked; downgrade drops the enum); `backend/app/academic_calendar.py` (`get_period_for_date`, `get_period_type_for_date`, `find_overlapping_period`, `add_period`, `PeriodOverlapError`); `backend/tests/test_academic_calendar.py`. D-027 added to the ledger; a Proposed answer written under Q-008.
Tests changed (named as required): `backend/tests/test_models.py::test_all_tables_and_enums_registered` now lists `academic_periods` (a table was added on purpose).
Result: `node scripts/test-all.mjs`: 900 tests, 4 checks, all pass. No frontend or visible text changed, so no i18n keys. Tasks 2 to 7 not started.
Not committed at the time of this entry.

## 2026-11-26 · Move dialog: faculty filter for the room step
Tool: Claude Code, claude-haiku-5-5
What I asked: on the room step of the Move Activity dialog, a faculty filter, so the professor picks the faculty whose rooms are offered.
What I got: `backend/app/availability.py`: each free room carries `faculty_id` and `faculty_name` (null for a campus room). `frontend/js/move.js`: a faculty select above the room select, with "All faculties" first and one entry per faculty of the free rooms (campus as "Campus"); the room list follows it, and each time step 4 opens it starts on all faculties. `frontend/pages/student/timetable.html`: the select. `frontend/i18n`: `timetable.moveFaculty`, `timetable.moveAllFaculties`. C-009 shape updated.
Design note: DESIGN.md asks for a mock before a changed screen is built. This is a field added to the confirmed step 4, placed like the other fields; the user asked for it directly. Flagged here for confirmation.
Tests changed (named as required): `backend/tests/test_professor_availability.py::test_a_free_room_has_the_room_fields` (exact key set now includes the two faculty fields); `frontend/tests/unit/move.test.js` "lists only the free rooms of the module, with their seats" (the fixture now has a third room, so the expected list has three rooms). Test rooms in move.test.js gained faculty fields. New tests: `test_each_free_room_says_which_faculty_owns_it`; the "faculty filter" describe block in move.test.js.
Result: backend professor tests pass; frontend 463 tests, lint and types pass. The full suite and the commit follow in the same session. No browser re-check this time (it would need another temporary session).

## 2026-11-26 · Professor schedule, step 4 (part 2): "Orarul meu" tab and the Move Activity dialog (frontend)
Tool: Claude Code, claude-haiku-5-5
What I asked: build the confirmed mock (DS-unispace-timetable-move): the "Orarul meu" tab for professors, the move button, the four-step dialog.
What I got:
- `frontend/js/move.js` (new): the four-step dialog. Step 1 lists the movable activities (course, groups, day and time, room), with the original date defaulting to the next day of that weekday; step 2 the new date; step 3 the modules from `/api/professors/me/availability` (busy ones disabled with the reason); step 4 the free rooms of that module with their seats. Submit posts the move, shows a toast, closes, and reloads the week. A refused move keeps the dialog open and shows the backend's reason.
- `frontend/js/pages/timetable.js`: the "Orarul meu" mode. The tab shows only to a PROFESSOR (`UniSpaceAuth.ready`). The faculty and entity filters hide, and the move button sits below the grid. An unlinked account gets the notice, no grid, and a disabled button.
- `frontend/js/api.js`: `professorTimetable`, `movableActivities`, `professorAvailability` (repeats `group_ids`), `moveActivity`.
- `frontend/pages/student/timetable.html`, `frontend/styles/components/timetable.css`: the markup and the dialog styles, tokens only.
- `frontend/i18n/ro.js`, `en.js`: 28 `timetable.*` keys in both languages.
- `frontend/js/types.d.ts`: the new API methods and `UniSpaceMove`.
Tests (written with the code, all in frontend/tests/unit): `move.test.js` (every step, the errors, stale answers, the callback, the language change), `timetable-my-schedule.test.js` (who sees the tab, the unlinked state, weeks, move button), `api-professor.test.js` (the wrappers, repeated `group_ids`, the POST body, a refused move).
Result: `node scripts/test-all.mjs`: 884 tests in 7 suites, 4 checks, with the frontend coverage gate at 100% (`vitest run --coverage`). Lint and types pass.
Browser check (headless Chrome over DevTools, throwaway script outside the repo): signed in as a professor with a temporary session, the "Orarul meu" tab is selected, the move button is enabled, the four steps run, and the modules and rooms come from the real API. The move itself was NOT submitted, so no activity was changed. Screenshots in `docs/design/screens/DS-unispace-timetable-move.*` (light and dark). Read and checked: the step pills now mark the current step (they had all looked the same). Not checked: the Romanian layout, the smallest width.
Known, not changed:
- The module reasons come from the backend in English (for example "Professor busy: …"), shown as they arrive (D-012).
- The room list includes "fara sala" (a placeholder room in the data) and rooms without seats; the free-room search lists it too. A data question for the user.
- The original date defaults to the weekday only; a weekly class in an off week is refused by the server with its reason.
Cleanup NOT done: the browser check used a temporary user (`ui-check@ulbsibiu.ro`, role PROFESSOR) and a temporary professor row, both in the local development database. The deletion was refused by the permission check, so both rows and the temporary session remain. The headless Chrome process and its profile folder in the Windows temp folder also remain. These need removing by hand or by a go-ahead.
Not committed at the time of this entry.

## 2026-11-26 · Professor schedule, step 4 (part 1): group fields for the move dropdown, and the draft mock
Tool: Claude Code, claude-haiku-5-5
What I asked: step 4 of PR 1 (the "Orarul meu" tab and the Move Activity modal).
What I got: the backend part the modal needs. `GET /api/professors/me/movable-activities` items carry `group_ids` (for the availability call) and `groups` (names, for the dropdown); `backend/app/routers/professors.py`. The mock `docs/design/mocks/DS-unispace-timetable-move.html` (all the states: not linked, the four steps, busy modules, no free room, a refused move), registered as `DS-unispace-timetable-move` with status `draft` in `docs/design/registry.yaml`. No frontend code is written yet: DESIGN.md says a new or changed screen is built only after the user confirms its mock.
Test changed (named as required): `backend/tests/test_professor_timetable.py::test_movable_items_say_whether_they_repeat`. It asserted the exact set of keys of a movable item; the two new keys are the intended change, so the set now includes `group_ids` and `groups`. New test: `test_movable_items_carry_their_groups_for_the_availability_check`.
Ledger: C-009 movable-activities shape updated (additive). Ledger lint passes.
Result: `node scripts/test-all.mjs`: 827 tests in 7 suites, lint and types pass. Not committed at the time of this entry.

## 2026-11-26 · Professor schedule, step 3: move one occurrence (backend) and the audit
Tool: Claude Code, claude-haiku-5-5
What I asked: step 3 of PR 1: `POST /api/professors/me/activities/{activity_id}/move`, with the approved answers (weekly move = exception with `is_cancelled = true` plus a new one-off; one-off move = new one-off and old one `CANCELLED`, imported ones marked `is_manually_modified`; whole modules; bookable room; no new date before today; 409/400/403; same-day move keeps the activity's own slot out of the checks; groups copied as `ActivityGroup` rows).
What I got: `backend/app/moves.py` (`move_occurrence`: the checks, then one atomic commit; an `IntegrityError` becomes 409). `backend/app/availability.py` (`slot_clashes`: the professor, group and room check, with reasons; shares the helpers of step 2). `backend/app/routers/professors.py` (the endpoint, with a `MoveIn` body). The response has the new one-off's id.
Audit: every timing read goes through `planning.occurrences()`, which applies exceptions, cancellations and moves, so the vacated slot is free for the free-room search, the timetable, the booking clash check and availability. Direct reads of activity timing outside it: none found (the movable list and the unit count read names and dates, not occurrences). The known gap is Q-018: `occurrences()` ignores `ActivityException.new_classroom_id`. The move never sets that field, so the gap does not affect it. No query was changed.
Tests: `backend/tests/test_professor_move.py`, 23 tests written before the code. One of them was wrong and was fixed before the first green run: it checked the whole week's timetable for Tuesday, but the moved one-off on Wednesday is in the same week. It now checks Tuesday's entries only. Named here as a change to a test I wrote this session.
Ledger: C-009 gained the POST endpoint (it is part of the approved step 3 spec, with no consumers yet). D-026's evidence line now says rules 1 to 6 are enforced by the endpoint, instead of "not yet". Ledger lint passes.
Result: `node scripts/test-all.mjs`: 826 tests in 7 suites, lint and types pass; `docker compose config` and `docker compose build backend` pass. Not committed at the time of this entry.

## 2026-11-26 · Ledger lint: crash on Windows consoles fixed
Tool: Claude Code, claude-haiku-5-5
What I asked: fix the ledger lint crash.
What I got: `docs/agents/tools/ledger-lint.py` switches stdout to UTF-8 at the start of `main()`, so the ✓ ✗ — messages print on a Windows console (cp1252). The lint logic is unchanged.
Result: `python docs/agents/tools/ledger-lint.py` passes with no environment workaround (two size warnings, as before). `--next D` now gives D-027. Not committed at the time of this entry.

## 2026-11-26 · Ledger: professor reschedule decision D-026 and contract C-009
Tool: Claude Code, claude-haiku-5-5
What I asked: update the ledger for the professor reschedule work and commit.
What I got: `docs/agents/DECISIONS.md`: D-026 (the six business rules: one occurrence, automatic approval, no cancel action, hard block on group and professor conflicts, vacated slot freed, unlinked professors have no activities), approved, confirmed 2026-11-26 on the user's pasted "Business Rules (Approved)". `docs/agents/CONTRACTS.md`: C-009 (`/api/professors/me/timetable`, `/movable-activities`, `/availability`), approved, consumers none yet. `python docs/agents/tools/ledger-lint.py --fix` passes (run with UTF-8 output: the default Windows console cannot print its check mark). It reports two size warnings, DECISIONS.md at 296 lines and CONTRACTS.md at 166 lines; the split into topic folders was not done.
Result: ledger only; no code changed. Committed on `feature/professor-my-schedule`.

## 2026-11-26 · Professor schedule, step 2: cascading availability for a day (backend)
Tool: Claude Code, claude-haiku-5-5
What I asked: step 2 of PR 1: `GET /api/professors/me/availability?date=&group_ids=&exclude_activity_id=`, reusable by PR 2 with several groups. Answers given: the modules are the existing 90-minute `planning.MODULES` (the spec's 2-hour list was not used); `exclude_activity_id` skips only that activity's occurrence on the requested date.
What I got: `backend/app/availability.py` (`day_availability`): for each of the 8 modules, `available`, `conflict_reason` (professor and group clashes, named) and `free_classrooms` (bookable rooms with no occurrence and no approved booking). `backend/app/routers/professors.py`: the endpoint (403 for non-professors and unlinked professors, 404 for an unknown group, 422 without a date). The room rule is the free-room search's: only bookable rooms; pending bookings do not block.
Tests: `backend/tests/test_professor_availability.py`, 23 tests written before the code (import error at first). One test was wrong and was fixed before the run: it passed the exclusion on both dates, so the other date was also excluded. It now checks the other date without the exclusion. Named here as a change to a test's request.
Result: `node scripts/test-all.mjs`: 803 tests in 7 suites, lint and types pass; `docker compose config` and `docker compose build backend` pass. Not committed at the time of this entry.

## 2026-11-26 · Professor schedule, step 1: professor resolution, "My schedule" and movable activities (backend)
Tool: Claude Code, claude-haiku-5-5
What I asked: step 1 of PR 1 of the professor reschedule flow: a helper that resolves the signed-in PROFESSOR to a `professors` row by `LOWER(email)`; `GET /api/professors/me/timetable?week_start=` returning `{linked, professor_id, activities}` for the week; and a movable-activities list (weekly plus upcoming one-offs) for the Move Activity dropdown.
What I got: `backend/app/professors.py` (`get_professor_for_user`); `backend/app/routers/professors.py` (both endpoints, 403 for non-professors, unlinked professors get `linked: false` and empty lists); `backend/app/routers/schedule.py` (the item builder moved into `activity_items` so both timetables share it; response unchanged); `backend/app/main.py` (router registered). The week uses `planning.occurrences`, so parity, exceptions, cancellations and moves apply. The timetable has no single-planning-unit filter: each activity uses its own unit, so a professor teaching in two faculties keeps both. The response has no `week_number`/`parity`, because a professor's week can span faculties with different units.
Tests: `backend/tests/test_professor_timetable.py`, 14 tests written before the code (import error at first). They cover the week's occurrences, parity, moves, cancellations, one-offs, other professors' and name-only rows, unlinked and non-professor access, week snapping, 422, movable items, and the case-insensitive lookup.
Result: `node scripts/test-all.mjs`: 779 tests passed in 7 suites, lint and types pass (after `ruff format` on the new files). Branch `feature/professor-my-schedule`, not committed. The frontend part of step 1 is not built here.

## 2026-11-26 · Email: the brand mark in every HTML email
Tool: Claude Code, claude-haiku-5-5
What I asked: add the app logo to all emails.
What I got: the brand mark (`frontend/public/brand-mark.png`, 128 px, 13 KB) is attached to each HTML email as an inline image (`cid:unispace-logo`) and shown at the top with the name "UniSpace". The full logo is 2 MB at 2048 px, too large for email, so it was not used. The text part has no logo. A copy of the image sits in `backend/app/assets/`, because the backend image only contains `backend/`; if the mark changes, both copies must be updated.
Tests: `test_every_html_email_carries_the_logo_inline` (3 messages) and `test_the_plain_text_part_has_no_logo`. In `test_user_text_is_escaped_in_the_html_part` one assertion was narrowed: it checked that no `<img` appeared at all, which the logo now contains; it checks the user's tag `<img src="x"` is absent instead. Named here as a change to an assertion.
Result: backend 248 passed; lint and types pass; ETL 114; frontend 402 passed. The pending-booking test that failed earlier passes: the local "whatever" booking is no longer in the database. Not committed.

## 2026-11-26 · Tests: emails sent by the test suite; a test that depended on the shared database
Tool: Claude Code, claude-haiku-5-5
What happened: the backend tests ran against the local database with `EMAIL_BACKEND=smtp` from `.env`, so each approve or reject in the endpoint tests sent a real email to a test account (such as accept.student@ulbsibiu.ro, which bounced).
What I changed: `backend/tests/conftest.py` has an autouse fixture that sets the console backend for every test. Checked by replacing `smtplib.SMTP` with a counter during the endpoint tests: no real connection.
Test changed (named as required): `tests/test_admin_users.py::test_list_shows_only_active_pending_invitations_newest_first`. It asserted that the whole invitation list held exactly its two rows, which holds only when the database has no other pending invitations. It now checks its own rows (found by email) and that the expired, revoked and used ones are left out. The endpoint is unchanged.
Known and not changed: the tests still run against the development database. A separate, empty test database is the proper fix (proposed, not done).
Result: backend 249 passed; ETL, frontend, lint and types pass. Not committed.

## 2026-11-26 · Email: emails not sent (stale backend container) and blank settings crash the start
Tool: Claude Code, claude-haiku-5-5
What I asked: why the emails were not being sent.
What I found: the backend container had started four hours earlier, before the email code and the `.env` email keys existed. It had no `EMAIL_BACKEND`, so it could not send. Docker reads `.env` only when a container is created, so `docker compose restart` does not pick up new values; `docker compose up -d backend` does. The SMTP settings in `.env` are `smtp` on smtp.gmail.com:587 with STARTTLS. A connection, STARTTLS and sign-in test succeeded in the container; no message was sent.
What I did: recreated the backend container (`docker compose up -d backend`). Defect found while reading the config: a blank setting (as `.env.example` leaves some) stopped the app from starting. `backend/app/config.py` now uses the default for a blank value. Test: `test_blank_settings_fall_back_to_the_defaults` (tests first; it failed with the RuntimeError).
Result: backend lint passes; backend 244 tests, 243 pass. One fails: `test_admin_bookings.py::test_the_pending_list_shows_each_requester_and_role`, because the local development database has a pending booking titled "whatever" (created 2026-11-25) that no test creates. Not changed: the test's assertion needs the user's decision (delete that row, or limit the test to its own bookings). Not committed.

## 2026-11-26 · Email service, step 2: emails wired into the invitation and booking decisions
Tool: Claude Code, claude-haiku-5-5
What I asked: step 2 of the email objective. The invitation email (full link, role, expiry) on `POST /api/admin/invitations`; the approval and rejection emails to the requester on the booking decision (the rejection with the admin's reason when there is one); no email for an admin's own booking, which is approved at once.
What I got:
- `admin_users.py`: `create_invitation` queues `send_invitation_email` with `APP_BASE_URL` + `/login?invite=<token>` after the save. The API response keeps its relative link, so Copy Link is unchanged.
- `admin_bookings.py`: `decide` queues the approval or the rejection email to the requester after the save, using the room, date, times, title and the admin's message.
- Nothing is sent for: a refused invitation (409), a refused decision (409, including a clash on approval), an admin's own booking, or a student's request until it is decided.
- Tests: `backend/tests/test_email_wiring.py`, 11 tests. The messages are recorded by replacing `send`. A failing SMTP server does not fail the invitation or the decision.
- Not covered by the spec and not changed: an admin cancelling an approved booking (`admin_cancel`) sends no email. Noted for the user.
What I did with it: tests first (4 of the 11 failed for the right reason before the wiring; 2 of my first test requests used times that are not booking modules, fixed in the test). Full run: backend 243 passed, ETL 114 passed, frontend 402 passed, all lint and type checks pass. Not committed.

## 2026-11-26 · Email service, step 1b: multipart HTML and the three bilingual messages
Tool: Claude Code, claude-haiku-5-5
What I asked: the email helpers (invitation, booking approved, booking rejected) with a plain-text and an HTML part, bilingual, with user text escaped. Answers given to the proposals: keep the link masking in the console; `logger.error` with the subject and error type only; `EMAIL_BACKEND` is the only switch; extend `backend/app/email_service.py`, not a new `services/` module.
What I got:
- `email_service.py`: `EmailMessage` gains `html`; SMTP sends a `multipart/alternative` when there is an HTML part; the console logs the text part only. `send_email(to_email, subject, text_body, html_body, hidden)` is the public send. `send_invitation_email`, `send_booking_approved_email`, `send_booking_rejected_email` (the reason is given only when present, in both languages). Each message is written in Romanian and English; the HTML escapes every user-supplied value (room, title, reason, link).
- Tests: 7 added to `backend/tests/test_email_service.py` (multipart, console text only, invitation bilingual with the link hidden in the console and the real link over SMTP, approved content, escaping, reason shown only when given). 17 in the file.
- Invitation expiry is shown in Romanian local time (Europe/Bucharest, from the Python zone database in the container; no new dependency). The user asked for local time instead of UTC.
- Not wired to the endpoints yet (steps 2 and 3).
What I did with it: tests first (the import failed as expected). Two of my own test mistakes fixed: each send opens its own SMTP connection, and the first ruff run had long docstring lines. Full run: backend lint and types pass; backend 232 passed; ETL 114 passed; frontend 402 passed. Frontend lint still fails with 12 errors that exist on `main` (see the previous entry). Not committed.

## 2026-11-26 · Email service, step 1: settings and EmailService (console and SMTP)
Tool: Claude Code, claude-haiku-5-5
What I asked: step 1 of the email objective, on branch `feature/email-service` (from `main`): the email settings in `backend/app/config.py` and `.env.example`, and an `EmailService` with a `console` and an `smtp` backend, queued on BackgroundTasks. Answers given: the console hides the invite link as `[link hidden]`; emails are bilingual (Romanian and English); STARTTLS only on port 587; `APP_BASE_URL` defaults to `http://localhost:8080`; a failed send is logged without the body and does not fail the response; the variables go in `config.py`.
What I got:
- `backend/app/config.py`: EMAIL_BACKEND (console by default; any other value fails at start), SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM_EMAIL, SMTP_FROM_NAME, SMTP_USE_TLS, APP_BASE_URL, with the defaults from the objective.
- `backend/app/email_service.py`: `EmailMessage`, `queue()` (adds the send to BackgroundTasks), `send()` (never raises; logs the subject and the error type only), and the two backends. The console backend replaces the `hidden` part of the body with `[link hidden]` and logs no address.
- `.env.example`: placeholders for every new variable; no value is set for a password.
- `backend/tests/test_email_service.py`: 10 tests (defaults, environment values, unknown backend, console masking and no connection, SMTP with STARTTLS, login, Romanian text, skipped TLS and login, failed send logged without secrets, queueing). The SMTP class is faked; no real connection is opened.
- Not wired into the invitation or booking endpoints yet (steps 2 and 3).
What I did with it: tests written first; the first run failed on the missing module. One of my own assertions was wrong (fixed). Log capture failed in the full suite: alembic's `fileConfig` disables loggers created before it; the test now re-enables the service logger for each test. Backend: 225 passed (3 warnings from third-party libraries). ETL: 114 passed. Frontend: 402 passed. Backend lint and types pass. Frontend lint fails with 12 errors in files this change does not touch (`components/`, `js/api.js`, `js/auth.js`, `js/bookings.js`, `i18n/i18n.js`); the frontend is unchanged from `main`. Not committed.

## 2026-11-25 · Admin Users: mock confirmed, 48-hour invitations, created date, Users tab built
Tool: Claude Code, claude-haiku-5-5
What I asked: the user confirmed the Users tab mock, and asked for three changes: a new invitation revokes only an expired pending invitation for the same email (an unexpired one still gives 409); invitations expire after 48 hours; the users list shows the account's created date (the "use the column" answer).
What I got:
- Backend: migration `20261125_d5a9f0c3b8e1` (invitation default expiry now + 2 days) and `20261125_e6b0a1d4c9f2` (users.created_at, existing accounts get the migration time). Model defaults updated. `GET /api/admin/users` items carry `created_at`. The 7-day test is now the 2-day test (`test_expiry_defaults_to_two_days_after_creation`); the list-fields test gained `created_at`.
- Frontend: the Users tab (`frontend/js/pages/admin-users.js`, markup and i18n keys in `ro.js` and `en.js`, tab switching in `admin-history.js`), API wrappers in `api.js` (a 204 resolves with null; a refused request keeps its body for the 409 message), types in `types.d.ts`. Tests: `admin-users.test.js` (23), `api.test.js` (+6), `login.test.js` (+4), and one behaviour test in `admin-history.test.js` (a load that works again clears the error; it also covers a branch my API change had moved).
- Ledger: D-025 wording (48 hours; only an expired pending invitation is revoked), C-008 (created_at, 48 hours); registry `DS-unispace-admin-users` set to implemented.
- `backend/tests/test_i18n.py`: `usersPage` added to the list of key namespaces the scan recognises (the list is not an assertion; without it the new keys were reported unused).
What I did with it: backend 215 passed, ruff, mypy, `alembic check` clean. Frontend 402 passed, coverage 100%, Biome 0 errors, tsc clean. Screenshots were not taken (Q-003: the tool is not chosen). Nothing committed or pushed by this session.

## 2026-11-25 · Admin Users: invitations, role changes and invite sign-in (backend and sign-in; Users tab mock drafted)
Tool: Claude Code, claude-haiku-5-5
What I asked: plan and build the approved "Users" tab on branch `feature/admin-users-tab` in three steps (migration; admin APIs and the invite sign-in hook; frontend). The user answered the six plan questions: a new `user_invitations` table with the old `invitations` table untouched; a valid invitation admits new accounts only, after the professor list; the link is `/login?invite=<token>`; admin-set roles persist; the token is stored in plain text; an expired pending invitation is revoked when a new one is made. Not committed or pushed.
What I got:
- Step 1: `backend/app/models/user_invitation.py`, `InvitationStatus` in `enums.py`, migration `20261125_b7e2d4a9c013_user_invitations.py` (native `invitation_status`, lower-case CHECK, partial unique index on `lower(email)` where pending, `expires_at` default now + 7 days, `invited_by` ON DELETE SET NULL). Tests in `backend/tests/test_user_invitations.py`; `test_models.py` table list updated.
- Step 2: `backend/app/routers/admin_users.py` (list with role filter, email search and paging; role change; invitations list, create, revoke), `backend/app/invitations.py` (token, expiry, lookup, announce), `backend/app/auth.py` (`decide_role` and `resolve_user`: invite for new accounts, admin-set roles kept), `backend/app/routers/auth.py` (`/auth/login?invite=` kept in the session, consumed by the callback), `users.role_set_by_admin` (migration `20261125_c4d1e8f2a7b9`). Tests in `backend/tests/test_admin_users.py` and `backend/tests/test_invitation_sign_in.py`. Ledger: D-025 added, D-020 noted as partly superseded, C-008 added, C-002 change line.
- Step 3, partial: `frontend/pages/shared/login.html` (id on the Google link) and `frontend/js/pages/login.js` pass a valid invite token to `/auth/login`; 4 tests in `frontend/tests/unit/login.test.js`. Mock drawn: `docs/design/mocks/DS-unispace-admin-users.html`, registry entry `DS-unispace-admin-users` status `draft`.
What I did with it: Backend 215 passed (was 178), ruff, mypy, `alembic check` and `docker compose build backend` pass. Frontend 372 passed with 100% coverage; Biome exit 0. The Users tab itself is not built: the mock is not confirmed yet (DESIGN.md). Nothing committed.

## 2026-11-25 · Graphical report rows for lint and typecheck in test-all.mjs
Tool: Antigravity, free prompt
What I asked: add a graphical report in the `test-all` script for the linter and typecheck, just like the one for the tests.
What I got:
- Updated `scripts/test-all.mjs` to split `Backend Lint` (Ruff check & format), `Backend Types` (mypy), `Frontend Lint` (Biome), and `Frontend Types` (TypeScript `checkJs`) into their own rows with progress bars, pass/fail status, elapsed time, and summary lines in `output/test-report.md`.
- Added `group` filtering so `node scripts/test-all.mjs backend|etl|frontend` still runs the lint, typecheck, and test rows for that group in CI.
What I did with it: Kept as implemented; verified with `node scripts/test-all.mjs`.

## 2026-11-25 · Linting, formatting & typechecking setup (Ruff, mypy, Biome, checkJs)
Tool: Antigravity, free prompt
What I asked: set up Ruff + mypy for backend, Biome + TypeScript `checkJs` for frontend, fix existing issues, wire them into `scripts/test-all.mjs` and `.github/workflows/tests.yml`, and verify all checks and ledger lint pass.
What I got:
- Backend: added `ruff` and `mypy` to `backend/requirements-dev.txt`, configured `backend/pyproject.toml` (excluding `alembic/versions`, ignoring FastAPI `B008`), converted `str, enum.Enum` to `enum.StrEnum`, added `from exc`/`from None` for `B904`, added `TYPE_CHECKING` imports in models, narrowed types in routers, and wrapped `E501` lines.
- Frontend: added `@biomejs/biome` and `typescript` devDependencies in `frontend/package.json` with `lint`, `lint:fix`, and `typecheck` scripts; created `frontend/biome.json` and `frontend/jsconfig.json`; added `frontend/js/types.d.ts` and JSDoc DOM casts; fixed Biome lint and formatting issues across JS files.
- CI & Runner: updated `scripts/test-all.mjs` so `backend` runs `ruff check . && ruff format --check . && mypy app/ && pytest -q` and `frontend` runs `npm run lint && npm run typecheck && npx vitest run --coverage --reporter=verbose` (automatically invoked by `.github/workflows/tests.yml`).
- Ledger: marked `Q-006` answered in `docs/agents/OPEN-QUESTIONS.md`.
What I did with it: Kept as implemented; verified with `ledger-lint.py --fix` and `node scripts/test-all.mjs`.

## 2026-11-25 · Admin rooms: paginate room list (15 per page)
Tool: Antigravity, free prompt
What I asked: in the admin page, under rooms section, paginate the result keeping a list of 15 entries and adding next/previous buttons to navigate through the pages, ensuring test coverage and i18n integration.
What I got:
- In `frontend/pages/admin/index.html`: added `#rooms-pager` (`#rooms-prev`, `#rooms-range`, `#rooms-next`) reusing `adminHistory.previous` / `adminHistory.next` and new `rooms.pagerAria` (`Pages` / `Pagini`) in `en.js` and `ro.js`.
- In `frontend/js/pages/admin-rooms.js`: added `PAGE_SIZE = 15`, `state.page`, slicing in `render()`, pager state/range label (`adminHistory.range`), and page resets on tab open, faculty change, and search input.
- In `frontend/tests/unit/admin-rooms.test.js`: added pagination unit test covering 15-per-page slicing, next/previous navigation, button disabled states, range label, and empty-search reset.
What I did with it: Kept as implemented; verified with `node scripts/test-all.mjs`.

## 2026-11-25 · Admin rooms: scroll to edit section on Edit click
Tool: Antigravity, free prompt
What I asked: in the admin page, on rooms, when clicking edit, automatically go to the page end where the edit section appears.
What I got:
- In `frontend/js/pages/admin-rooms.js`: called `editCard.scrollIntoView({ behavior: "smooth", block: "start" })` after `openEditor(room)` in the Edit button click handler.
- In `frontend/tests/unit/admin-rooms.test.js`: added a unit test verifying `scrollIntoView` is called when clicking Edit.
What I did with it: Kept as implemented; verified with `docker compose --profile test run --rm frontend-test` and `node scripts/test-all.mjs`.

## 2026-11-24 · test-all: live progress back, every suite listed, bars fill as tests finish
Tool: Claude Code (Haiku 5.5), build
What I asked: put the progress display back: list every suite from the start, and fill each green bar as its tests complete.
What I got: in a terminal the live display is the default again. The first frame lists all seven suites as waiting. Each bar fills per test as output arrives. `TEST_ALL_PLAIN=1` gives the one-line-per-suite output, for a terminal that keeps every redraw. Checked: a recorded live run replayed at 80 columns ends with one block; the first frame lists all seven suites; 1,528 frames show a suite running.
What I did with it: `scripts/test-all.mjs` changed in the working tree. Not committed: the file also has other uncommitted changes that were not made in this step. I could not see the user's terminal, so whether the block repeats there is not verified.

## 2026-11-24 · test-all: no redraw by default
Tool: Claude Code (Haiku 5.5), build
What I asked: fix the test-all script: it outputs a new graph every time it updates. The earlier fix (cutting lines to the terminal width) did not solve it.
What I got: the live display (bars redrawn in place) is now off by default. Each suite prints its bar once, when it finishes, with a failure reason under a failed suite. `TEST_ALL_LIVE=1` turns the live display on in a terminal. Checked: a full run with output to a file shows one line per suite and no escape codes.
What I did with it: `scripts/test-all.mjs` changed in the working tree. Not committed: the file also has other uncommitted changes that were not made in this step.

## 2026-11-24 · test-all: live progress no longer leaves a copy of the block on each update
Tool: Claude Code (Haiku 5.5), build
What I asked: the test-all script prints a new graph every time it updates.
What I got: the live display redraws by moving the cursor up as many rows as it drew. A line wider than the terminal wraps onto a second row, so the cursor move falls one row short and each redraw leaves a copy. Reproduced: at 60 columns, every refresh added a "Test run" block. Fix in `scripts/test-all.mjs`: each line is cut to the terminal width (colour codes kept), and the bar can shrink to zero width in very narrow terminals. Checked by replaying the recorded output through a terminal emulator at 60 and 40 columns: one block remains.
What I did with it: `scripts/test-all.mjs` changed in the working tree. Not committed: the file also has other uncommitted changes that were not made in this step.

## 2026-11-24 · Room description (access notes) in the timetable; ledger P1 and P2 approved
Tool: Claude Code (Haiku 5.5), build
What I asked: the user approved proposals P1 and P2. Access notes are not shown on the Free now card, but in the timetable: a room description list between the filters and the timetable, when a room is selected or when the timetable opens from a Free now card.
What I got:
- Ledger: D-024 (the classroom ETL never writes admin-managed room fields) approved and confirmed 2026-11-24. C-007 (admin room attributes API) added and confirmed. C-003 change 2026-11-24 (6) for `/api/classrooms` and `/api/classrooms/free`, confirmed. `ledger-lint.py --fix` passes; it warns that DECISIONS.md and OPEN-QUESTIONS.md are long and should be split (not done).
- Backend: `GET /api/classrooms` rows carry `has_projector`, `board_type`, `access_notes`, `equipment_notes` (`backend/app/routers/classrooms.py`). Test: `test_the_room_list_carries_the_room_attributes`.
- Frontend: `tt-room` description list in `frontend/pages/student/timetable.html`, shown only in room view; `frontend/js/pages/timetable.js` fills it from the room list (access notes, or "Unspecified"); CSS `.tt-room` in `frontend/styles/components/timetable.css`; key `timetable.roomAccess` (ro, en).
- Tests first: `frontend/tests/unit/timetable-room-description.test.js` (3 tests, failed for the right reason before the code).
- Mock `docs/design/mocks/DS-unispace-timetable-room.html`; registry entry for DS-unispace-timetable updated with the screenshots.
- Screenshots: `docs/design/screens/DS-unispace-timetable.room.{light,dark,small}.png`. A sample access note was set on one room for the screenshot and cleared back to unspecified afterwards.
What I did with it: on branch `feature/classroom-attributes-equipment`. Suites: backend 178, ETL 114, frontend 366 (658); coverage gate passed. Not committed or pushed at the time of this entry.

## 2026-11-24 · Classroom attributes: admin Rooms tab and Free Now (frontend)
Tool: Claude Code (Haiku 5.5), build
What I asked: "do not merge, but implement what you said": build the admin Rooms tab and the Free Now changes from the drawn mocks.
What I got:
- Admin page: a third tab, Rooms (`frontend/pages/admin/index.html`, script `frontend/js/pages/admin-rooms.js`). Filter by faculty (all, campus, faculties) and by name. Edit panel: bookable, projector (unspecified, yes, no), board type, access notes (255), equipment notes (500). Save sends the form; unspecified clears to null.
- Client: `api.js` gains `adminClassrooms` and `patchAdminClassroom`. `admin-history.js` hides the Rooms panel when another tab is chosen.
- Free Now: the "verified only" checkbox is removed (the spec says only Faculty, Min seats and Projector). The projector tag stays as it was. Access and board are not shown on the card.
- Dictionaries: new `adminRooms.*` and `rooms.*` labels in ro and en; `free.verifiedOnly` removed. Two new keys first clashed with existing `rooms.title` and `rooms.intro` (the student Rooms page); renamed to `adminRooms.*` before the commit.
- Tests first: `frontend/tests/unit/admin-rooms.test.js` (new, 15 tests), `api.test.js` (1 new), `free.test.js` (the verified-filter assertion changed to assert the checkbox is gone; named here).
- Mocks: `DS-unispace-admin-rooms.html` and `DS-unispace-free-rooms.html` brought in line with the build.
- Screenshots (headless Chrome, admin and student sessions): `docs/design/screens/DS-unispace-admin-rooms.{light,dark,small,editor.light}.png`, `DS-unispace-free-rooms.{light,dark}.png` (refreshed).
What I did with it: on branch `feature/classroom-attributes-equipment`. Suites: backend 177, ETL 114, frontend 363 (654). Coverage gate passed. Not committed or pushed yet at the time of this entry.

## 2026-11-24 · Classroom attributes: schema, ETL protection, admin and Free Now API (backend), mocks for the UI
Tool: Claude Code (Haiku 5.5), /plan then build
What I asked: a simplified spec. Keep has_projector nullable (backfill NULL), add board_type (enum), access_notes (VARCHAR 255), equipment_notes (free text, VARCHAR 500). No access_type column, no equipment tables. Admin list and PATCH of room attributes; Free Now returns the attributes and filters by min capacity and projector. ETL must not overwrite the admin fields. Then the UI, after confirmation.
What I got:
- Migration `f3a9c2d71e05` (head after `a7c3e91f0d52`): has_projector nullable, backfilled to NULL; access_status renamed to access_notes VARCHAR(255); board_type enum; equipment_notes VARCHAR(500). Round trip (downgrade, upgrade) checked on the local database.
- Models: `classroom.py`, `enums.py` (BoardType, lowercase values), `models/__init__.py`.
- Routers: `backend/app/routers/classroom_attributes.py` (GET and PATCH under `/api/admin/classrooms`, ADMIN only; reuses `require_admin` and `faculty_condition`); `classrooms.py` (Free Now adds board_type, access_notes, equipment_notes); `main.py` registers the router.
- Tests: `backend/tests/test_classroom_attributes.py` (5 new), `etl/schedule/tests/test_loader_db.py` (1 new: a rerun keeps the admin fields).
- Mocks drawn, not built: `docs/design/mocks/DS-unispace-admin-rooms.html` (status draft in `registry.yaml`), and a Projector badge added to `docs/design/mocks/DS-unispace-free-rooms.html` (the registry entry stays `implemented`; the change is marked as a draft).
- Ledger: not changed. Proposals P1 (ETL protection) and P2 (C-003 change) are in the report for approval.
What I did with it: on branch `feature/classroom-attributes-equipment`. Backend 177 passed (baseline 172), ETL 114, frontend 347; `node scripts/test-all.mjs` passed (638). `docker compose config` and `docker compose build backend` pass. The admin Rooms tab and the Free Now UI are not built, waiting for mock confirmation. Not pushed.

## 2026-11-24 · Student room booking, step 2: booking endpoints and conflict check
Tool: Claude Code (Haiku 5.5), /plan then build
What I asked: after the defaults were confirmed, build POST /api/bookings (conflict check against recurring activities and approved bookings, 409 on a clash), GET /api/bookings/my, DELETE /api/bookings/{id} (owner only, pending only, soft cancel), and Free Now fields. Decisions from the user: any signed-in role books; admin bookings are approved at once; professors wait for approval.
What I got:
- New router `backend/app/routers/bookings.py`, registered in `backend/app/main.py`.
- `backend/app/routers/classrooms.py`: the free-room search counts approved bookings and returns `start_time` and `end_time`; `free_until` is unchanged.
- Tests: `backend/tests/test_bookings_api.py` (30 new).
- Contract C-005 added; C-003 change note added; Q-017 opened for cancelled and moved occurrences, which the shared helper ignores.
What I did with it: on branch `feature/student-room-booking`. Backend 142 passed, ETL 113, frontend 252. `docker compose config` and `docker compose build backend` pass. Not committed or pushed. The Bookings page move to `pages/shared` is not done in this step.

## 2026-11-24 · Decision messages limited to 100 characters
Tool: Claude Code (Haiku 5.5), build
What I asked: the admin can enter very long messages that show as one long line on the student page; limit the reason to 100 characters.
What I got: the limit is 100 in the API (decision and cancel bodies), the database rule (migration `a7c3e91f0d52` tightens the CHECK from 1000 to 100; round trip checked), the two text boxes (maxLength 100) and the hints in both languages. Tests: the two over-limit tests now use 101 characters; the test names changed to `..._over_100_...`.
What I did with it: on branch `feature/23-admin-booking-review`. Suites: backend 172, ETL 113, frontend 347 (632). Committed after the suites passed.

## 2026-11-24 · Admin cancel of an approved booking: rejected, with a message
Tool: Claude Code (Haiku 5.5), build
What I asked: when an admin cancels an approved booking, allow a message and give the booking the status rejected.
What I got:
- Backend: POST /api/admin/bookings/{id}/cancel takes an optional message (1000 characters max, blank means none); the booking becomes `rejected` with the decision recorded. Tests updated: `test_an_admin_cancels_another_users_future_approved_booking` is now `..._as_rejected` (it asserted `cancelled`), and two new tests (no message, over 1000 characters).
- Admin history: the cancel confirmation has the same message box as the pending rejection; the status message says the booking was cancelled and marked rejected. Test `asks first, then cancels...` updated to that wording; one new test sends the trimmed message.
- Contract C-006 updated. Screenshot of the confirmation: out of the repo (the registry screenshot still shows the list).
What I did with it: on branch `feature/23-admin-booking-review`. Backend 172, frontend 347.

## 2026-11-24 · Booking history: admin tabs and paged list (frontend)
Tool: Claude Code (Haiku 5.5), build
What I asked: confirm the mock; with no faculty chosen, list all bookings; 15 a page with Previous and Next; build and commit.
What I got:
- Admin page: two tabs, Pending requests (the existing queue) and Booking history. Filters: faculty (All, Campus, faculties), room (all rooms, or the faculty's rooms), status. No faculty means all bookings. 15 a page with Previous, Next and a range label. Cancel with a confirmation, only for approved bookings that have not started.
- `frontend/js/pages/admin-history.js`, `frontend/js/api.js` (adminBookings, adminCancelBooking), `frontend/styles/components/forms.css` (filter-bar), `frontend/pages/admin/index.html`.
- Tests: `frontend/tests/unit/admin-history.test.js` and `admin-history-lists.test.js` (new).
- Screenshots: docs/design/screens/DS-unispace-admin-history.{light,dark}.png; registry DS-unispace-admin implemented.
Known limit: a failed faculty list shows its message until the next successful bookings load (the status line is shared).
What I did with it: on branch `feature/23-admin-booking-review`. Suites: backend 170, ETL 113, frontend 346 (629). The i18n scan prefix list gained `adminHistory` (backend/tests/test_i18n.py), so its keys count as used.

## 2026-11-24 · Admin page: placeholders removed; booking history backend
Tool: Claude Code (Haiku 5.5), build
What I asked: remove the placeholders from the admin page; then the booking-history task (step 1 backend, step 2 frontend).
What I got:
- Admin page: the sample bumps list and the semester-setup cards removed, with their keys (bumpsTitle, setup*). The footer's "placeholder build" line is shared by every page and is not changed.
- Backend step 1: `GET /api/admin/bookings` (faculty_id incl. campus, classroom_id, status, limit/offset, total, newest first) and `POST /api/admin/bookings/{id}/cancel` (admin cancels a future approved booking). Tests: `backend/tests/test_admin_history.py` (8), written first and red before the code. Contract C-006 updated.
- Step 2 frontend: mock `docs/design/mocks/DS-unispace-admin-history.html` drafted; registry draft. Not built until confirmed.
What I did with it: on branch `feature/23-admin-booking-review`. Backend 170.

## 2026-11-24 · Bookings page copy: intro, admin note and submit label
Tool: Claude Code (Haiku 5.5), build
What I asked: the intro line was not suitable, and the submit button must not say "Send request" when the booking is approved at once.
What I got: new intro (students' and organizations' requests wait for an admin; admin bookings are approved at once), admin note reworded, and the submit button reads "Book the room" for an admin and "Request to book" for everyone else (Romanian: "Rezervă sala" / "Trimite solicitarea"). The label is a dictionary key, so it follows the language. Keys: bookings.book and bookings.requestBook added, bookings.send removed. Tests: 3 new in bookings-page.test.js.
What I did with it: on branch `feature/23-admin-booking-review`. Frontend 319; all suites run below. Not committed or pushed. Not re-captured in a screenshot.

## 2026-11-24 · Issue #23: admin review page and the requester's note (frontend)
Tool: Claude Code (Haiku 5.5), build
What I asked: the mock for the admin review page was confirmed; build it, and show the administrator's message to the requester.
What I got:
- Admin page `frontend/pages/admin/index.html`: the sample stats and queue replaced by the real request table; script `frontend/js/pages/admin-bookings.js` (Accept, Reject with an optional message, clash message, empty card). The bumps and semester-setup sections are unchanged (other features). The page's title is now "Booking requests", as in the mock.
- Requester: `frontend/js/pages/bookings.js` shows "Note from the administrator: ..." on a decided request that has a message.
- `api.js`: pendingBookings, decideBooking. `utilities.css`: `.visually-hidden`; `base.css`: a global `[hidden]` rule (the empty card stayed visible without it).
- i18n: admin.* keys rewritten for the new page; obsolete sample keys removed; placeholder.approved and bumpProposal/rejected cleaned up (the toast tests now use placeholder.icsDownload).
- Tests: `frontend/tests/unit/admin-bookings.test.js` (15) and a note test in bookings-page.test.js.
- Screenshots (temporary admin and student, removed afterwards): docs/design/screens/DS-unispace-admin.{light,dark}.png and refreshed DS-unispace-bookings; registry entries implemented.
What I did with it: on branch `feature/23-admin-booking-review`. Suites: backend 162, ETL 113, frontend 316. Not committed or pushed.

## 2026-11-24 · Issue #23: admin review of booking requests (backend)
Tool: Claude Code (Haiku 5.5), build
What I asked: implement issue #23 on a new branch: admins review pending booking requests, accept or reject them with an optional message, and the requester sees the outcome.
What I got:
- Branch `feature/23-admin-booking-review`, from `feature/student-room-booking` (the booking model lives there, not on main).
- `booking.py`: decided_by_id, decided_at, decision_message (CHECK: at most 1000 characters). Migration `3b4860b5bd9c` (round trip checked; alembic check clean).
- `backend/app/routers/admin_bookings.py`: GET /api/admin/bookings/pending, POST /api/admin/bookings/{id}/decision (admin only; approval re-checks clashes). Registered in main.py.
- `bookings.py`: booking responses carry decided_at and decision_message.
- Tests: `backend/tests/test_admin_bookings.py` (10, written first and red before the code).
- Ledger: C-006 added; C-005 change note; registry DS-unispace-admin draft with mock `docs/design/mocks/DS-unispace-admin-bookings.html`.
What I did with it: all suites pass (575: backend 162, ETL 113, frontend 300). Frontend not changed: the admin page and the requester's message display need the mock confirmed first (DESIGN.md). Not committed or pushed.

## 2026-11-24 · Booking block outlined in the timetable
Tool: Claude Code (Haiku 5.5), build
What I asked: an approved booking's right edge was lost in the grid lines; add highlighting so the card reads as its own block.
What I got: `.tt-block--booking` in timetable.css now has a full 1px accent outline (4px on the left, as other blocks) and the tinted hover token as its background.
What I did with it: CSS only, no test change. Checked in light and dark headless Chrome; screenshots refreshed in docs/design/screens. Not committed or pushed.

## 2026-11-24 · Free-slot polish in the room view
Tool: Claude Code (Haiku 5.5), build
What I asked: make the room-view free slots clean and modern: no border or text at rest (a faint plus), a 150ms hover with a tint, border and a + Book label; past slots blank and dimmed; a muted helper line above the grid for a bookable room.
What I got:
- Tokens: `--color-slot-hover-bg`, `--color-slot-hover-border`, `--color-slot-icon` in tokens.css (all three theme blocks). The hover values are your rgba values, now tokens (DESIGN.md: no raw colours in components).
- `frontend/styles/components/timetable.css`: resting, hover and focus, past, and hint styles. `grid.js`: plus and label spans; past slots blank. `timetable.js`: label "+ Book", past name "Past", helper line `#tt-hint` shown for a bookable room.
- i18n: bookings.bookSlotShort, timetable.bookHint; bookings.bookSlot removed (unused).
- Tests updated for the new structure (grid-free-slots, timetable-free-slots) and the helper line checked.
- Screenshots refreshed: docs/design/screens/DS-unispace-timetable-grid.{light,dark}.png (resting state only; hover not captured).
What I did with it: on branch `feature/student-room-booking`. All suites pass: 565 (backend 152, ETL 113, frontend 300). Not committed or pushed.

## 2026-11-24 · Approved bookings shown in the room timetable
Tool: Claude Code (Haiku 5.5), build
What I asked: once approved, a booking should appear in the timetable.
What I got:
- `backend/app/routers/schedule.py`: with room_id, approved bookings of the week are added as BOOKING items (pending and cancelled ones are not).
- Frontend: BOOKING kind in `grid.js` and `timetable.js` (label Booking / Rezervare, block `tt-block--booking`, legend swatch), details show priority "Not specified" when null.
- Tests: 2 backend tests in `test_bookings_api.py`; `frontend/tests/unit/timetable-bookings.test.js` (2).
- Contract C-003 change note (4).
What I did with it: on branch `feature/student-room-booking`. Backend 152, ETL 113, frontend 300 (565 total). Not committed or pushed. The timetable screenshots in docs/design/screens predate this change and are not refreshed.

## 2026-11-24 · Q-017 confirmed: cancelled and moved occurrences in the shared helper
Tool: Claude Code (Haiku 5.5), build
What I asked: the user confirmed the proposed answer to Q-017 (a cancelled occurrence does not block; a moved one blocks its new time).
What I got:
- `backend/app/planning.py`: `occurrences()` drops CANCELLED activities and cancelled occurrences, applies moves (new date and time, found from either date), and returns each occurrence with its own `start_time`, `end_time` and `day`.
- `backend/app/routers/schedule.py`, `classrooms.py`, `bookings.py`: use the occurrence's day and times; the booking check's own cancel handling is removed (the helper does it).
- Tests: `backend/tests/test_occurrences.py` (new, 6); `test_bookings_api.py` gets a moved-course test; `test_free_now_reports_the_searched_window` now expects `free_until` 21:10 (intended by Q-017).
- Ledger: Q-017 answered; Q-018 opened for a move to another room; C-003 change note.
What I did with it: on branch `feature/student-room-booking`. Backend 150, ETL 113, frontend 298. Timetable behaviour changed too (it uses the same helper): cancelled classes no longer show; moved ones show at their new time. Not committed or pushed.

## 2026-11-24 · Student room booking, steps 3 and 4: Bookings page, room view and Free Now actions
Tool: Claude Code (Haiku 5.5), build
What I asked: after the mocks were confirmed and Q-003 closed, build the Bookings page (moved to pages/shared, real data) and the two entry points: free slots in the room view of a bookable room, and a Book action on each Free Now card. Screenshots in light and dark.
What I got:
- Bookings page: `frontend/pages/shared/bookings.html` (moved from pages/student/bookings), script `frontend/js/pages/bookings.js`, nginx route updated.
- Room view: `frontend/js/grid.js` draws free modules as buttons; `frontend/js/pages/timetable.js` builds them for bookable rooms only; past modules disabled.
- Free Now: `frontend/js/pages/free.js` adds a Book action per card.
- Styles: `.tt-free` (timetable.css), `.room-card-wrap` (room-card.css), `.booking-list`, `.booking-meta` (tables-and-lists.css).
- i18n: bookings.* keys rewritten in ro.js and en.js; unused status.requested removed; bookings.projector and bookings.outlets kept for the room pages.
- Tests: bookings-page.test.js, bookings-page-without-list.test.js, grid-free-slots.test.js, timetable-free-slots.test.js; free.test.js and bookings.test.js extended.
- Bug found by the tests and fixed: changing the faculty kept the room chosen from the link.
- Screenshots (headless Chrome, PATTERN-007, temporary student and bookings, removed afterwards): docs/design/screens/DS-unispace-{bookings,timetable-grid,free-rooms}.{light,dark}.png. Registry entries are implemented.
What I did with it: on branch `feature/student-room-booking`. Frontend 298 tests with the 100% gate, backend 143, ETL 113. Not committed or pushed.

## 2026-11-24 · Student room booking, step 2 follow-up: campus null, D-023, booking data layer and UI drafts
Tool: Claude Code (Haiku 5.5), build and /plan
What I asked: return null (not the text Campus) for a room with no faculty (D-012); record D-023 (approved); build the data layer for steps 3 and 4 and draw the UI mocks.
What I got:
- Backend: `faculty_name` is null for a campus room; test added; C-005 updated.
- D-023 added as approved; the ledger index updated.
- `frontend/js/api.js`: myBookings, createBooking, cancelBooking (send helper now shared with PUT); tests in `api.test.js`.
- `frontend/js/bookings.js` (new, pure helpers): the Bookings link and its reading, status labels; tests in `frontend/tests/unit/bookings.test.js`.
- i18n: `bookings.statusPending` and `bookings.statusRejected` in ro.js and en.js.
- Mocks (draft, not built): `docs/design/mocks/DS-unispace-bookings.html`, `DS-unispace-timetable-grid.html`, `DS-unispace-free-rooms.html`; registry entries set to draft.
What I did with it: on branch `feature/student-room-booking`. The screens (steps 3 and 4) are not built: DESIGN.md requires a confirmed mock first. All suites pass (backend 143, ETL 113, frontend 259). Not committed or pushed.

## 2026-11-24 · Student room booking, step 1: bookings table
Tool: Claude Code (Haiku 5.5), /plan then build
What I asked: after the plan was approved, add the `bookings` table (UUID id, user and classroom foreign keys, date, start and end time, title VARCHAR(255), native `booking_status` enum, created_at) with an Alembic revision; update the Activity docstring and D-015 so bookings are not activities.
What I got:
- New model `backend/app/models/booking.py`; `BookingStatus` in `enums.py`; exports in `models/__init__.py`.
- Revision `backend/alembic/versions/20261123_58cba83b6174_bookings_table.py`. Downgrade also drops the enum type, which autogenerate left out.
- Tests in `backend/tests/test_models.py` (5 new; the table-set assertion now includes `bookings`).
- D-015 now says student bookings live in `bookings`; its Confirmed date is 2026-11-24.
What I did with it: on branch `feature/student-room-booking`. Upgrade, downgrade and re-upgrade checked against the compose database; `alembic check` reports no differences. All suites pass (backend 112, ETL 113, frontend 252). Nothing is committed or pushed.

## 2026-11-24 · CI workflow split into 3 parallel test suites
Tool: Antigravity, free prompt
What I asked: modify GitHub workflows to run on push and PR; divide the test suite into the 3 configured test suites (backend, ETL, frontend) and run all 3.
What I got:
- Updated `.github/workflows/tests.yml` to run on `push` and `pull_request` (plus `workflow_dispatch`).
- Split the test execution into 3 parallel jobs (`Backend Tests`, `ETL Tests`, `Frontend Tests`) using a matrix with `fail-fast: false`.
- Updated `scripts/test-all.mjs` to support an optional suite argument (`node scripts/test-all.mjs [backend | etl | frontend]`) while preserving full run behavior when invoked without arguments.
- Updated artifact uploads to save separate reports (`test-report-backend`, `test-report-etl`, `test-report-frontend`).
What I did with it: On branch `fix/header-row-swap`. Tested argument handling and workflow configuration.

## 2026-11-24 · Header listener cleanup and Google picture removal synchronization
Tool: Antigravity, free prompt
What I asked: clean up document-level click and keydown listeners across header rebuilds to prevent detached DOM retention and duplicate handling; update Google sign-in to assign the picture claim unconditionally on every login so omitting the picture claim clears any previous avatar URL.
What I got:
- In `backend/app/auth.py`: updated `resolve_user` to unconditionally set `user.picture = picture`, correctly clearing the avatar when Google omits the claim on subsequent logins. Added regression test `test_google_login_clears_picture_when_claim_is_omitted` in `backend/tests/test_auth.py`.
- In `frontend/components/header.js`: maintained references to the active document-level `click` and `keydown` handlers (`activeCloseMenu`, `activeKeyDown`) and added `teardownMenuListeners()` called at the start of `UI.buildHeader` and exposed on `UI.teardownHeader`.
- In `frontend/tests/unit/header.test.js`: added unit test asserting listener removal across header rebuilds. 100% frontend coverage maintained.
What I did with it: On branch `fix/header-row-swap`. Tests passing across backend and frontend suites.

## 2026-11-24 · Header profile dropdown and user picture
Tool: Antigravity, free prompt
What I asked: remove the menu button; add the user profile picture obtained through Google OAuth in the top right corner; move the theme and logout buttons from the header into a dropdown unfolding under the profile picture on click, along with routing to a placeholder settings page. Keep button functionalities intact.
What I got:
- Added `picture` column to `users` (String 1024, nullable) with Alembic migration `e5c1a7d890b2`.
- Updated `resolve_user` and `UserOut` to store and expose Google OAuth `picture` claim.
- Updated `CONTRACTS.md` (C-002).
- Removed `.nav-toggle` and "Menu" button, keeping navigation directly accessible on the second row.
- Replaced header theme toggle and logout in the header bar with an interactive profile menu trigger and dropdown displaying the user's avatar (or initial placeholder), containing the theme button, a placeholder `/settings` route, and the logout button.
- Added `/settings` route in `infra/nginx/default.conf` and `frontend/pages/shared/settings.html`.
- Added required keys to `ro.js` and `en.js` (`header.profileMenu`, `header.settings`, `settings.title`, `settings.heading`, `settings.lead`).
- Updated unit tests in `header.test.js` to cover dropdown unfolding, outside clicks, and keyboard Escape behavior.
What I did with it: On branch `fix/header-row-swap`. Tests pass across suites.

## 2026-11-23 · Student onboarding: faculty and study formation on first sign-in
Tool: Claude Code (Haiku 5.5), /plan then /build, free prompt for the approval
What I asked: on a student's first sign-in, a blocking dialog asks for the faculty (a dropdown of all faculties), then for the study formation of that faculty; both are stored on the user row in nullable columns that are filled only for students. Branch feat/student-onboarding. The user approved the plan and skipped the design mock.
What I got: migration b0f9c8035187 (two nullable columns, FKs with ON DELETE SET NULL; autogenerated, reviewed); `User.needs_onboarding`; `GET /auth/me` and the sign-in responses carry the fields; `PUT /api/me/study-profile` (student only, the formation must belong to the faculty, 403 and 422 otherwise); the formation query moved into `faculty_groups` and shared with `/api/groups`; `frontend/components/onboarding.js` and its CSS; `api.js` gained a PUT helper; 14 onboarding keys in ro.js and en.js; api.js added to the shared head (found in a browser check: the dialog failed silently without it). Tests: backend 105, ETL 113, frontend 246, 464 in all; frontend coverage 100%. Browser check (headless Chrome, Q-003 still open, ad-hoc): light, dark and the formation step looked right; a PUT through nginx saved, /auth/me showed the choice, another faculty's formation returned 422, a signed-out PUT 401. A throwaway student row was used for the check and deleted afterwards.
What I did with it: ledger: D-022 added (approved, confirmed 2026-11-23); C-004 added; C-002 changed (/auth/me fields); ARCHITECTURE updated; lint passes. The seeder scripts/seeders/seed_demo_course.py now takes --professor-email, so the address is no longer in the file. Test-key prefix "onboarding" added to backend/tests/test_i18n.py. Committed on feat/student-onboarding; not pushed.

## <YYYY-MM-DD> · <short title>
Tool: <assistant, model, and /command or free prompt>
What I asked: <one or two lines>
What I got: <what the assistant produced>
What I did with it: <kept, changed, rejected, merged; where it went>
```

---

## 2026-11-23 · Professors ETL, step 1: professors table and professor_id columns
Tool: Claude Code (Haiku 5.5), free prompt, with the user's answers to the plan questions
What I asked: step 1 of the professors pipeline. A professors reference table (id from the ULBS API, name, normalized unique email), a nullable indexed `activities.professor_id` filled by the schedule loader from `professorId` (no foreign key), and a nullable `users.professor_id`. The user's answers: the professor list comes from an API in step 2; merged rows take the professor only when all entries agree; the smaller choices are accepted. The user also said the professor list will drive an automatic PROFESSOR role, Google sign-in stays, and the admin gets a separate sign-in with hardcoded credentials (not built; see the open proposal).
What I got: `backend/app/models/professor.py`; the two columns; migration `fb4b7e6ca5da` (autogenerated, reviewed, additive); loader change that reads `professorId` and sets `professor_id` only when every merged entry agrees; tests first in backend and ETL. `node scripts/test-all.mjs`: backend 77 passed, ETL 70 passed, frontend 207 passed. `docker compose config` and `docker compose build backend` pass. Alembic is at the new head and existing user rows are kept.
What I did with it: on branch `feat/professors-etl`, not committed or pushed. Q-015 added as answered (email source from an API, step 2). Pending a PROPOSAL, not built: the automatic PROFESSOR role from the list (changes Q-009 and C-002), and the admin hardcoded-credentials sign-in (conflicts with D-013 and the rule against writing secrets into files).

## 2026-11-23 · ETL refactor: one folder per pipeline
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: put each ETL pipeline in its own folder under etl/ with its scripts and tests (etl/schedule/, etl/professors/), not in one shared layout.
What I got: the schedule pipeline (downloader.py, loader.py and their tests) moved with git mv into etl/schedule/; etl/professors/ created with a placeholder __init__.py (its code comes with Step 2). Imports, the Dockerfile entrypoint (python -m etl.schedule.downloader), the test-all path (etl) and ARCHITECTURE.md updated. No assertions changed. node scripts/test-all.mjs: backend 77, ETL 70, frontend 207 passed; the ETL image builds and its entrypoint runs.
What I did with it: not committed or pushed.

## 2026-11-23 · Demo seeder: "Demo Course" in IE102 on Friday for the ing faculty
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: a seeder under scripts/seeders that adds "Demo Course" (Curs Demo) for the ing faculty on Friday in an open slot of room IE102, group "test", with the professor address the user gave, so the app can be checked end to end.
What I got: scripts/seeders/seed_demo_course.py. It picks a random module that no activity of the room overlaps, reuses or creates the group "test" and the professor row, links the activity to the current planning unit, and is safe to re-run. Run once: added Friday 16:20-17:50 in IE102 (parity ALL, type COURSE, priority 5, status APPROVED). A second run added nothing. An SQL check found no other IE102 activity overlapping that slot.
What I did with it: the data is in the local database only. The seeder is not in test-all. The professor address is written in the seeder file as the user asked, which is personal data in a file: move it to an argument or .env before committing that file. Not committed or pushed.

## 2026-11-23 · Coverage of the new code: tests for the professors pipeline and the sign-in race
Tool: Claude Code (Haiku 5.5), free prompt asking whether the work is complete
What I asked: whether anything else is left, and whether the work can be called complete.
What I got: measured coverage with pytest-cov. The new code had gaps: the sign-in path for a refused write (auth.py lines 99-102), read_documents, load_professors, the professors CLI and the extract error paths. Added tests for each: backend/tests/test_auth_race.py, etl/professors/tests/test_professors_extract_errors.py, test_professors_load_files.py, test_professors_load_run.py, test_professors_cli_run.py. Result: app/auth.py 100%; professors pipeline 100% except the __main__ guard. node scripts/test-all.mjs: backend 95, ETL 113, frontend 223 passed, 431 in total.
What I did with it: not committed or pushed. The schedule pipeline (loader, sync, download, cli) and a few backend lines (planning.py, schedule router, db.py) were already under 100% before this session and are not covered by this change; they are listed for a decision, not fixed here.

## 2026-11-23 · Step 4: admin login modal built (mock confirmed)
Tool: Claude Code (Haiku 5.5), free prompt with the confirmed mock DS-unispace-admin-login
What I asked: the discreet "Acces administrator" link on the login page and the modal with username and password, posting to /auth/admin-login, with an inline error on 401 and entry to the admin state on success.
What I got: frontend/components/admin-login.js (modal, focus trap, Escape, busy state, 401 and failure messages, re-translation on language change), frontend/styles/components/admin-login.css (tokens only), the modal and link in frontend/pages/shared/login.html, eight admin.* keys in ro.js and en.js, frontend/tests/unit/admin-login.test.js (16 tests). Coverage for admin-login.js is 100% on all four measures. Screenshots (light and dark) of the link page and of the open modal, saved as docs/design/screens/DS-unispace-admin-login.* and DS-unispace-login.* (the login screen changed); the registry entry is implemented.
Tests: node scripts/test-all.mjs: backend 94, ETL 99, frontend 223 passed, 416 in total. The first frontend run had one failure (the opener was taken from the focused element, which a click does not set); fixed by recording the link itself.
What I did with it: the endpoint is /auth/admin-login, as approved in Step 3 (nginx gates /api/). Not committed or pushed. Not checked: a real sign-in with the admin credentials in a browser, because .env has no ADMIN_USERNAME or ADMIN_PASSWORD set.

## 2026-11-23 · Step 4: admin login mock (waiting for confirmation)
Tool: Claude Code (Haiku 5.5), free prompt with the Step 4 brief
What I asked: a discreet "Acces administrator" link on the login page that opens a modal with username and password, posts to the admin sign-in, shows an inline error on 401, and enters the admin state on success.
What I got: docs/design/mocks/DS-unispace-admin-login.html (draft, three states: link, modal, 401 error) and a registry entry DS-unispace-admin-login with status draft. The brief's path /api/auth/admin-login is replaced by /auth/admin-login, as approved for Step 3, because nginx gates /api/ for signed-out visitors.
What I did with it: no frontend code yet. DESIGN.md requires the user to confirm a new screen element before it is built. Not committed or pushed.

## 2026-11-23 · Step 3: role on every sign-in and the admin sign-in (D-020, D-021)
Tool: Claude Code (Haiku 5.5), free prompt with the Step 3 brief and the user's answers and approvals
What I asked: the role chain on Google sign-in (professor list on any domain, then a student association hook, then @ulbsibiu.ro as student, otherwise 403), and a POST admin sign-in with the ADMIN_USERNAME and ADMIN_PASSWORD pair from .env, returning the same session cookie.
What I got: D-013 superseded by D-021; D-020 and D-021 added; C-002 rewritten; Q-007 and Q-009 marked superseded by D-020. backend/app/auth.py rewritten (resolve_user, decide_role, is_student_association hook, admin_credentials_match with secrets.compare_digest, ensure_admin_user); POST /auth/admin-login in backend/app/routers/auth.py; ADMIN_USERNAME and ADMIN_PASSWORD in config and .env.example (empty = admin sign-in off). Invitations are no longer read for sign-in. Login page text in ro.js and en.js now says that sign-in is limited to @ulbsibiu.ro accounts or registered faculty members.
Existing tests whose assertions changed, by name: test_university_email_without_hd_is_rejected (renamed; asserted the invitation wording, now the new rule); test_existing_university_row_is_linked_and_role_resolved (role PROFESSOR became STUDENT: not in the list); test_known_external_sub_is_rejected_unless_listed_as_professor (303 became 403: an external address needs the professor list); test_invitation_no_longer_admits_an_external_address (303 became 403; invitations removed); the sign_in helper in test_auth.py now uses a university address (the admin and role tests still assert the same things). DENIED text updated. No assertion was weakened.
Tests: 17 new backend tests (roles, professor tiers, admin login). node scripts/test-all.mjs: backend 94, ETL 99, frontend 207 passed. Smoke test: POST /auth/admin-login answers 401 directly and through nginx while no admin credentials are set.
What I did with it: not committed or pushed. Consequence to know: an external account that is not a listed professor, including a student-organization account created earlier, can no longer sign in until the student association tier is built. The .env needs ADMIN_USERNAME and ADMIN_PASSWORD set to turn the admin sign-in on.

## 2026-11-23 · D-019 approved; the stored id is kept when the API changes it
Tool: Claude Code (Haiku 5.5), free prompt with the user's approval of the proposal and the answer on the edge case
What I asked: approve the decision "one email is one professor" (D-019), and handle the case where the API drops a stored id and gives the same email a new id.
What I got: D-019 written as approved and confirmed. `plan_rekeys` and `rekey_professor`: on a full run the stored row takes the new id and users.professor_id and activities.professor_id move from the old id to the new one; a partial run only reports the refusal. Tests first: 5 new ETL tests (3 pure, 2 against PostgreSQL). `node scripts/test-all.mjs`: backend 77, ETL 99, frontend 207 passed. Live reload from the local files: 206 stored, 0 moved, 0 refused, table still 206 rows.
What I did with it: the re-key is my design choice (the decision text says so): it moves references instead of deleting anything. Not committed or pushed.

## 2026-11-23 · Professors load: one person per email (Q-016 answer)
Tool: Claude Code (Haiku 5.5), free prompt with the user's answer to Q-016
What I asked: treat records with the same normalized email as one person; keep one id (the one stored, else one used by an activity, else the smallest) and warn with the dropped id.
What I got: `merge_records` groups by normalized email and returns the kept records, the repeated ids and the (dropped, kept) pairs; `build_preferences` reads the stored ids and activity professor ids. Warnings are printed by the CLI. Tests first: 94 ETL tests pass; `node scripts/test-all.mjs`: backend 77, ETL 94, frontend 207 passed. Live reload from the local files: 206 distinct professors stored, 2 duplicates warned, 0 refused, table still 206 rows.
What I did with it: Q-016 marked answered. Not committed or pushed. Proposed a decision (below) for the rule "one email, one professor id"; not written to DECISIONS.md until approved.

## 2026-11-23 · Professors ETL, step 2: extract to files, load into the professors table
Tool: Claude Code (Haiku 5.5), free prompt with the step 2 brief
What I asked: a standalone professors pipeline, run on demand by an admin: extract every faculty's professors (all pages, 500 per page) to local files, normalize (id, name, email; email stripped and lower-cased; null or blank email skipped), deduplicate by id across faculties, and load with an idempotent upsert that never truncates or deletes.
What I got: `etl/professors/` with `extract.py`, `load.py`, `cli.py` and four test files (extract, load, load against PostgreSQL, CLI). `write_json_atomic` moved to `etl/common.py` so both pipelines share it. Tests first; `node scripts/test-all.mjs`: backend 77, ETL 89, frontend 207 passed. Live run against the ULBS API: 9 faculties, 208 distinct professors, 206 stored, 2 left out because their email belongs to another id, 4 repeats across faculties, 3 skipped for a missing or invalid email or id. A second load gave the same counts with no new rows.
What I did with it: the duplicate-email case is recorded as open question Q-016 and needs your decision. Not committed or pushed. Local data files (data/professors) and the local database now hold personal data from the live run; both are outside git.

## 2026-11-23 · ETL: split the schedule downloader into one module per step
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: split the schedule downloader so that each step has its own script and tests.
What I got: `etl/schedule/sync.py` (steps 1-2: faculties and planning units), `download.py` (step 3: weekly schedule files), `loader.py` (step 4, unchanged), `cli.py` (the command line that replaces `downloader.py`), and `common.py` (the timeout and the table formatter). The tests follow their modules; `test_downloader.py` became `test_faculties_fetch.py`. Function bodies moved unchanged; only imports changed. The Dockerfile entrypoint is now `python -m etl.schedule.cli`. node scripts/test-all.mjs: backend 77, ETL 70, frontend 207 passed. The ETL image runs its CLI, and pyflakes is clean on the new modules.
What I did with it: not committed or pushed.

## 2026-11-23 · AGENTS.md: run and update all tests after every change
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: an instruction, in the agent instruction file, to verify all existing tests after every code change and update them where needed.
What I got: AGENTS.md hard rules: after every code change run `node scripts/test-all.mjs`; fix what the change broke; update a test only when the new behaviour is intended, and name each updated test in the report; never delete a test to get green or weaken an assertion silently; ask the user when unsure which side is wrong. Also added to the definition of done and the commands list.
What I did with it: not committed.

## 2026-11-23 · GitHub Actions: the three suites on every push and pull request
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: a GitHub Action that runs the three test suites on every commit, push or PR.
What I got: `.github/workflows/tests.yml`, triggered by push (all branches), pull_request and manual dispatch. On ubuntu-latest it creates `.env` from `.env.example` with placeholder values only (no secrets), runs `node scripts/test-all.mjs`, and uploads `output/test-report.md` as an artifact even when a suite fails. YAML checked; not yet run on GitHub.
What I did with it: not committed or pushed. The first run on GitHub is the real check.

## 2026-11-23 · Live colour progress bars in scripts/test-all.mjs
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: visual status with colours and a real-time progress bar per suite.
What I got: before each suite, a count of its tests (pytest --collect-only, vitest list --json) gives the bar a total. In a terminal the three bars redraw in colour (green, red on failure, yellow while running); with a pipe or in CI one plain line per suite is printed. NO_COLOR turns colour off; TEST_ALL_LIVE=1 forces the live display. Checked by forcing the live display and reading the frames: counts climb to 75/75, 66/66 and 207/207. The failing-test display was not exercised.
What I did with it: not committed.

## 2026-11-23 · One command for all tests: scripts/test-all.mjs
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: a single command that runs all tests and writes a report; whether a terminal runner like the one in the exams project is overengineered.
What I got: that runner is a 1,645-line terminal UI with its own Postgres and Cypress handling; not used. `scripts/test-all.mjs` (about 130 lines) runs the backend, ETL and frontend suites in Docker in turn, and writes output/test-report.md (totals, a table, the tail of any failing suite). Exit code 0 when all pass. Ran once: 348 tests passed (75 backend, 66 ETL, 207 frontend). output/ added to .gitignore. The failure path was not exercised.
What I did with it: not committed.

## 2026-11-23 · Decision D-018: frontend unit tests use Vitest and jsdom (approved)
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: approval of D-018, the dev-only test tooling, recorded in the decisions ledger.
What I got: D-018 added to DECISIONS.md (approved, confirmed 2026-11-23) with its index line. The app stays plain HTML, CSS and JavaScript (D-003 unchanged). Ledger lint passes.
What I did with it: not committed.

## 2026-11-23 · Frontend unit tests extended to every browser script
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: add the remaining frontend scripts to the unit tests (the decision to extend the scope).
What I got: tests for the i18n runtime, the shared components (ui, footer, header, language and theme toggles, toast, app), the session script (auth.js) and the login page. The coverage gate now covers every browser script: 207 tests, 100% statements, branches, functions and lines. No source change in this step. Backend tests pass.
What I did with it: not committed. The second decision (recording the test tooling as a ledger decision) was not written: it needs approval first.

## 2026-11-23 · Frontend unit tests with Vitest (100% coverage of the new scripts)
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: complete unit tests, with full coverage, for the frontend components and functions that are no longer placeholders, using Vite.
What I got: Vitest (Vite's test runner) in jsdom: `frontend/package.json` (dev-only), `frontend/vitest.config.js` (coverage gate 100% for api, grid, modules, free and timetable), `frontend/tests/` (setup, helpers, and five test files, 110 tests). Tests load the real page markup and dictionaries. A compose service `frontend-test` (profile `test`) runs them in a container. The app is unchanged in how it is served. Small source simplifications so that every branch can be reached: free.js (`roomHref` always gets a date, `setStatus` without fallbacks, unused `locale()` removed), timetable.js (`fill`, `drawGrid`, dialog and close guards that the markup makes unnecessary, and an address lookup that is skipped when no entity list loaded). Result: 110 passed; coverage 100% statements, branches, functions and lines. Backend tests 75 passed. ledger candidate PATTERN-009 added; architecture doc updated.
What I did with it: not committed. Not covered: the other scripts (auth, header, footer, app, components, login) were not in scope.

## 2026-11-22 · Header brand shows the logo mark
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: the green square next to the UniSpace text should contain the logo.
What I got: `frontend/public/brand-mark.png` (the logo mark on the light tile, 128 px); `header.js` shows it as an image in place of the gradient placeholder; `header.css` keeps the size and adds a thin border so the tile shows on a white header. Checked in the browser on the login page in both themes. Backend tests 75 passed.
What I did with it: not committed.

## 2026-11-22 · Favicon from the logo; colour scheme from the logo (light and dark)
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: add the logo in frontend/public as the favicon; update the colour scheme to match it, good in both light and dark themes.
What I got: colours sampled from the logo: navy #0e243c, teal #08a896. Light: navy text and primary, darker teal for links and focus (bright teal is too faint on white). Dark: brightened teal for primary and links on navy. Every text pair is at least 5.3:1 (AA). `tokens.css` and `DESIGN.md` updated; `theme-color` meta is the navy. Icons made from the mark on a light rounded tile (readable on light and dark browser tabs): `frontend/public/favicon.ico`, `favicon-32.png`, `apple-touch-icon.png`; linked from `head.html`. nginx serves `/public/` and `/favicon.ico` without a session. Checks: icon URLs answer 200 signed out; login page screenshot in both schemes. Backend tests pass.
What I did with it: not committed. Open: the header brand mark is still the gradient placeholder, not the logo.

## 2026-11-22 · Free now lists the rooms free for the current module
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: on load, with no time frame chosen, the free now page lists the faculty's rooms free in the current 1.5-hour module, and shows until when each is free.
What I got: free now sends the current module's start and end (the next module during a break); the status line names it ("In module 14:40–16:10"); the list refreshes every 30 seconds when the module changes; the card shows the free-until time (next booking, or 21:10). `free.checkedAt` replaced by `free.inModule`. No backend change. Backend tests 75 passed. Browser check with the clock fixed at 15:00: 7 rooms for 14:40–16:10, sorted with 21:10 first, no console errors.
What I did with it: not committed.

## 2026-11-22 · Free rooms page: a faculty must be chosen first
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: on the free now page, no rooms until a faculty is selected, and prompt the user to select one.
What I got: the faculty list starts on a placeholder ("Alege o facultate") and the "All faculties" option is removed; without a faculty no request is made, the list is empty and the status line asks for a faculty (`free.pickFaculty`). The select gets the focus on load. Dictionaries updated (`free.allFaculties` replaced by `free.chooseFaculty` and `free.pickFaculty`). Backend unchanged (faculty stays optional in the API). Backend tests 75 passed. Browser check: no faculty gives no cards and the prompt; a faculty with a custom interval gives 18 rooms; no console errors.
What I did with it: not committed.

## 2026-11-22 · The after-21:10 closure applies to the current day only
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: clarify that no booking is closed after 21:10 for later days; only the free-now list for today is empty after 21:10.
What I got: the backend refused any start-only search after 21:10, whatever the date. Now only the current day is refused (400); a later day returns no rooms for a start-only search at that time, and module intervals on any day work. Test added. Backend tests 75 passed. The frontend needed no change.
What I did with it: not committed.

## 2026-11-22 · Free now uses the exact local time; bookings are whole modules; nothing after 21:10
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: free now calculates the exact local time on each visit; the last module ends at 21:10 and nothing is bookable after it; a room is booked for one or more whole 1.5-hour modules.
What I got: planning.py: MODULES table, `booking_window` (no times: the module containing now, or the next during a break; a start only: the same from that time; start and end: must be module boundaries; after 21:10: refused). The free endpoint uses that window; `free_until` is never null (21:10 when nothing follows). frontend/js/modules.js shares the table with the grid. Free-now sends the exact local time on load, on tab entry and when the page is shown again; after 21:10 it shows a message and does not search. Custom intervals are chosen by module. Messages added to ro/en; `free.freeRestOfDay` removed. Tests: backend 74 passed. Browser check at 21:27 (after the last module): the message, the module pickers, the range message, a custom search; no console errors. Daytime behaviour checked by the backend tests only. C-003 updated (user request).
What I did with it: not committed.

## 2026-11-22 · Timetable follows the module schedule (08:00 to 21:10)
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: the timetable follows the module convention: 90-minute modules with a 10-minute break, 08:00-09:30 up to 19:40-21:10.
What I got: grid.js: 79 ten-minute rows, 08:00 to 21:10; the time column shows each module's range; day lines fall at module starts (every 100 minutes). Activities keep their real times. Real data: 5,673 activities start and end on the module grid; 479 (about 8%) do not (45 to 60 minute slots such as 08:10-09:00), and they are shown at their recorded times. Browser check: one group timetable, 14 blocks, eight module rows, Sunday column; no console errors checked on this page.
What I did with it: not committed. The 479 off-grid activities are open: keep the recorded times or snap them to modules.

## 2026-11-22 · Sunday column on the timetable
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: add Sunday to the timetable.
What I got: grid.js draws seven day columns (Monday to Sunday); the timetable CSS has seven columns; `day.sun` added to ro.js ("Dum") and en.js ("Sun"). The API already returned Sunday items, so no backend change. Backend tests 71 passed; both scripts pass a syntax check.
What I did with it: not committed. Not re-checked in the browser.

## 2026-11-22 · Timetable shows one planning unit per week
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: the timetable page shows the schedule only for the corresponding planning unit.
What I got: `/api/schedule` takes an optional `faculty_id`; with it, only that faculty's unit covering the week is drawn; without it, the unit most of the entity's recurring activities use in weeks covering this one. One-off rows are always shown. The week number comes from that unit only; the old fallback to any faculty's unit is removed. `timetable.js` sends the selected faculty (not `campus`). Real data: a room with activities from two faculties now shows 18 (ing) or 21 (sti) activities instead of a mix. Tests: backend 71 passed (3 new). C-003 updated (user request).
What I did with it: not committed. Free rooms still consider every unit; not changed, as the request was about the timetable.

## 2026-11-22 · /api/* gated by nginx; endpoints recorded as C-003
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: record the endpoints, and gate the /api/* routes as well (signed in only).
What I got: infra/nginx/default.conf: `location ^~ /api/` now runs auth_request on /auth/me (signed out: plain 401); `/health` stays a public exact location. Checked with curl: signed out 401 on /api/faculties and /api/schedule, signed in 200, /health 200; the temporary user was removed. CONTRACTS.md: C-003 (approved, confirmed 2026-11-22) lists every route, its parameters, response shape and errors. ARCHITECTURE.md: the boundary note now says /api/ is signed in only. frontend/js/api.js: a 401 sends the visitor to /login. Ledger lint passes.
What I did with it: not committed. D-010 (proposed) already covers the gate; its promotion is left to the user.

## 2026-11-22 · Liber acum and Orar: schema, API, both pages (branch feat/liber-acum-timetable)
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: build the two pages, Liber acum (free rooms) and Orar (weekly timetable), with the endpoints from the spec, on a separate branch, with the i18n dictionaries.
What I got: migration d41f7c2a9e10: `activity_groups` (every group of a merged activity; backfilled from `activities.group_id`), `classrooms.is_bookable` (default true) and `classrooms.is_field_verified` (default false). Endpoints: `GET /api/classrooms/free`, `GET /api/classrooms`, `GET /api/schedule`, `GET /api/faculties`, `GET /api/groups`, `GET /api/professors`. Week parity is counted per planning unit (D-014). The ETL loader links every study group of a merged slot. Frontend: `pages/student/rooms/free.html`, `pages/student/timetable.html`, `js/api.js`, `js/grid.js`, `js/pages/free.js`, `js/pages/timetable.js`, `styles/components/room-card.css`; ro/en keys added, 3 unused keys removed. Full ETL run against the ULBS API: 6,145 activities, 7,242 group links, 655 activities with several groups. Tests: backend 68 passed (new `test_timetable_api.py`), ETL 66 passed (new merged-group test). Browser check on the running stack (headless Edge over DevTools, temporary signed-in user, removed afterwards): both pages, both languages, no console errors.
What I did with it: branch `feat/liber-acum-timetable` from `main`. Not committed. Open items are listed in the report: nginx does not gate `/api/`, and the iCal button is hidden.

## 2026-11-22 · Open questions answered (Q-002, Q-013, Q-014); Q-003, Q-006, Q-008 deferred
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: address the open questions.
What I got: Q-002: `main` is the release and deploy branch (version scheme still open). Q-013: the proposed answer confirmed (date 2026-11-22). Q-014: the admin selects the scope; the meaning of "whole duration" is still open. Q-003: after a frontend and an end-to-end flow exist. Q-006 and Q-008: to be configured later.
What I did with it: ledger updated; lint passes. Not committed.

## 2026-11-22 · ETL chapter closed: open items resolved
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: resolve every open item so the ETL chapter can close.
What I got: (1) fresh-database run: a new empty database, the full pipeline (migrations and all four steps), 6,152 activities inserted, the same unparsed and warning cases; the test database was dropped afterwards. (2) The 2 rows that changed on the first load are explained: one merged an unlinked entry (professor names joined), one merged a missing-type entry (type LAB to COURSE, by the precedence rule). (3) test_auth: the count covered every user in the table, so it failed whenever a real account existed; it now counts only the test's own account. (4) test_models: table names and the renamed class updated. (5) data/ added to .gitignore (generated, re-creatable). (6) ARCHITECTURE.md: ETL section added. Backend 48 passed; ETL 64 passed. Ledger lint passes.
What I did with it: scheduling is not set up; it depends on the deploy plan (Q-005) and is left open. Local commit on feat/etl-faculties, not pushed.

## 2026-11-22 · Loader decisions: unlinked entries, Optional as Course, missing type warned
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: entries with no study group are stored with no group; `Optional` and entries with no type map to Course, and the missing-type entry gets a warning; entries with no time stay unparsed with the exact reason.
What I got: loader updated; tests 64 passed. Full load: 14 activities inserted (entries with no group), 2 updated (existing rows changed; cause not yet checked), 6,152 unchanged on the second run. Unparsed: 21 (13 empty time slots, 8 with no time slots). Warnings: 1 entry with no type, stored as Course.
What I did with it: not committed. Open: the cause of the 2 updated rows is unchecked.

## 2026-11-22 · ETL step 4: loader writes schedules to the database
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: step 4: load the schedule files into classrooms, student groups and activities, idempotently, with the rules from the answers: one row per (room, day, parity, start, end); name "Didactic Activity"; priority 5; capacity null when unknown; entries without a room (and online entries) not stored; admin-edited rows never changed.
What I got: migration bc1469b9b255 (classrooms.capacity nullable; classrooms.external_id unique on its own; student_groups.external_id unique). Models updated. `etl/loader.py`: parse, merge contiguous time slots, group, room fetch (unfiltered list plus `?faculty=` per faculty, paginated: 565 rooms), upserts, stale-row removal (kept if an exception or change request points at the row), report. Wired into the downloader as `--step load`; `--step all` now runs steps 1 to 4.
What I did with it: ETL tests 60 passed (loader rules and database behaviour). Full load: 9 files, 6,917 entries, 6,138 activities stored (all priority 5, none admin-edited), 374 classrooms (113 with unknown capacity, 7 rooms taken from the schedule because the rooms list does not have them), 855 student groups. A second run inserted and deleted nothing (6,138 unchanged). Unparsed: 42 entries with no study formation id, 21 with no usable time, 8 with an activity type outside the mapping. Backend: 42 passed; test_auth fails as before; test_models does not import. Not committed.

## 2026-11-21 · One command runs the whole ETL pipeline
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: a single command that starts the pipeline for all faculties.
What I got: the default `--step` is now `all`, which runs steps 1 to 3. `--step sync` and `--step schedules` remain for partial runs, and `--faculty` works for all steps. The docstring shows the commands.
What I did with it: ETL tests pass (28, including a test for the defaults). The command `docker compose --profile etl run --rm etl` ran all three steps for the 9 faculties in about 16 s: 9 planning units stored, 9 schedule files written. Not committed.

## 2026-11-19 · ETL step 3: weekly schedule files in data/schedules
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: step 3: read the current planning units from the database, download `GET /api/faculties/{code}/schedule/weekly?planning_time_unit_id=...` with the given timeouts and a semaphore of 2, save each as `data/schedules/{name}_{code}.json` in an envelope (faculty, planning unit, fetched_at, raw schedule), with per-faculty error handling, a CLI filter and a summary. No parser, no endpoints.
What I got: `download_schedules` with `load_current_units`, `build_envelope`, `fetch_weekly_schedule`, `write_json_atomic` (temporary file, then rename), and a CLI flag `--step schedules` (default `--step sync` keeps steps 1 and 2). The compose `etl` service mounts `./data` at `/app/data`.
What I did with it: the probe for sti: HTTP 200, 0.9 s, 666 KB compact. The schedule payload is `{success, message, data}`, with `data` keyed by day name (Luni, Marti, Miercuri, Joi, Vineri), 510 items for sti. The live run saved all 9 faculties in 0.6 to 3.7 s each; sizes 506 KB to 3.6 MB pretty-printed (`indent=2`, under the 5 MB limit). Tests: ETL 26 passed. Not committed. `data/` is untracked and not in `.gitignore` (flagged to the user).

## 2026-11-19 · ETL step 2: active planning unit per faculty
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: Step 2 of the ETL: model and migration for `planning_time_units` (UUID id, faculty FK with cascade, integer external_id, year, name, display_name, type, dates, is_current, unique (faculty, external_id)); fetch the active semester or module per faculty (semester first, then module; isCurrent, date fallback); upsert with a semaphore of 3 and per-faculty error handling; a summary table; a `--faculty` CLI flag.
What I got: migration `a9cda1e005be` (autogenerated, then fixed: USING cast for text to integer, named FK for the downgrade). Model updated. ETL: `fetch_planning_units`, `pick_current`, `fetch_active_planning_unit`, `upsert_planning_unit`, `sync_planning_units`, `format_summary`, and a CLI with `--faculty` and `--year`. Live check: `active_only=true` returned Modul 2 (isCurrent false) and dropped Modul 1 (isCurrent true), so the code sends `active_only=false` and selects by isCurrent locally. Expected result for sti: external_id 12, Modul 1, module, confirmed.
What I did with it: the live run stored one current unit for each of the 9 faculties; a second run left 9 rows. Tests: ETL 17 passed (selection, fetch order, upsert idempotence, one current per faculty). Backend 42 passed; `test_auth::test_second_login_does_not_duplicate` still fails, as before. Fixed my own backend tests, which used the code "dre" (a real row now). Not committed.

## 2026-11-19 · ETL stores faculties in the database
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: make sure the faculties GET in the ETL populates the faculties table.
What I got: `etl/downloader.py` maps each API faculty (`id` -> `code`, `name`) and upserts into `faculties` by code (`upsert_faculties`). The ETL image now builds from the repo root with the backend code and requirements, runs `alembic upgrade head`, then the pipeline. The compose `etl` service gets `.env` and `DATABASE_URL`, and waits for `db`.
What I did with it: tests in `etl/tests/test_faculties_db.py` (3 DB tests rolled back, plus the mapping test) and the 4 fetch tests: 7 pass in the etl image. The live run stored 9 faculties; a second run left 9 rows. Not committed. Note: `docker compose run` does not rebuild the image, so run `docker compose --profile etl build etl` after ETL changes.

## 2026-11-19 · Schema for planning units, ETL binding, exceptions and change requests
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: the user approved the four decisions (D-014 to D-017) with "ok".
What I got: decisions added to DECISIONS.md (approved, confirmed 2026-11-19). Alembic revision 6a3817a9edb2: tables `faculties`, `planning_time_units`, `rule_change_requests`; `classrooms` gets `faculty_id`, `external_id`; `activities` gets `planning_time_unit_id`, `external_id`, `is_manually_modified`, `specific_date`, `professor_name`, with a unique (unit, external_id) and a weekday CHECK; `event_exceptions` renamed to `activity_exceptions` and given new times, reason and author. Models updated, `event_exception.py` removed, `activity_exception.py` added. New tests in `backend/tests/test_planning.py` (11 tests).
What I did with it: `off_limits` is NOT built (Q-014 open). `test_models.py` is not updated, so it fails at import (the old `EventException` name) and its table-set assertion is stale. Needs the user's OK. Checks: new tests pass; the migration downgrades and re-upgrades. `test_auth.py::test_second_login_does_not_duplicate` was already failing and is not investigated. Not committed.

## 2026-11-19 · Open questions answered in detail; index rebuilt
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: the user answered the open questions in detail (parity mapping, API format, id types, off-limits marks, faculty scope, permanent changes, sign-in, roles, design board).
What I got: `OPEN-QUESTIONS.md` updated. Answered: Q-001, Q-004, Q-007, Q-009, Q-010, Q-011, Q-012. Parity mapping recorded in Q-013 (0 = ALL, 1 = ODD, 2 = EVEN). New open questions: Q-013 (ULBS JSON format, to be discovered together), Q-014 (scope of a day-level off-limits mark). Q-002 has a rephrased version because the user did not understand it. Lint passes.
What I did with it: ledger only. The decision proposals (parity, ETL sync, one-off and permanent changes, off-limits table) wait for the user's OK. Not committed.

## 2026-11-19 · Schema questions answered; ledger updated
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: (answers to the schema questions) keep `activities`, add planning unit link, external_id, is_manually_modified, specific_date; rename `event_exceptions` to `activity_exceptions`; keep day_of_week 1-7 and the status names; parity explained by week (ODD/EVEN/ALL); the API returns room capacity; add a faculties table; one-off changes by the professor, permanent ones by an admin request; the API gives the active period, and the admin can mark days or rooms off limits.
What I got: `OPEN-QUESTIONS.md`: Q-008 has the answer (partly: the active period and parity; holidays and inverted weeks still open); new Q-010 (off-limits model), Q-011 (all nine faculties or only dre), Q-012 (request table or direct edit). Ledger lint passes.
What I did with it: ledger only, no code or migration yet. Decision PROPOSALS for parity, ETL sync and one-off or permanent changes are waiting for the user's OK. Not committed.

## 2026-11-19 · ETL runs as an opt-in container (profile etl)
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: a way to start the ETL pipeline, for now only the faculties part, without it starting on every `docker compose up`.
What I got: `etl/Dockerfile` (python:3.12-slim, httpx, runs `python -m etl.downloader`) and an `etl` service in `docker-compose.yml` with `profiles: ["etl"]`. Run with `docker compose --profile etl run --rm etl`.
What I did with it: `docker compose config` passes. The default service list is unchanged (db, backend, frontend, pgadmin). The container run printed 9 faculties. Not committed.

## 2026-11-19 · ETL step 1: fetch and check the faculties endpoint
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: create branch for the ETL downloader; add etl/downloader.py with an async fetch_faculties() (httpx, 30s timeout, raise_for_status) and a __main__ block that prints the top-level keys, the count and the first faculty; show the list of faculties with their ids.
What I got: GET https://schedule.ulbsibiu.ro/api/faculties returns {"success", "message", "data"} with 9 faculties; each has id (e.g. "dre"), name, connection ("faculty_dre"), dean, dean_email. httpx is already in backend/requirements.txt (>=0.27), so no dependency was added.
What I did with it: branch feat/etl-faculties (from main). Added etl/__init__.py, etl/downloader.py and etl/tests/test_downloader.py (4 tests with httpx.MockTransport; pass in a python:3.12-slim container). The ETL is not in the backend image, so it is not covered by `docker compose run --rm backend pytest`. Not committed.

## 2026-11-17 · Database password required; deploy moved to Oracle Cloud; project brief saved
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: make the Postgres password required in compose; change the deploy answer from Vercel to Oracle Cloud; save the course description in the context file.
What I got: `POSTGRES_PASSWORD` has no fallback in `docker-compose.yml` (compose stops with a message if .env does not set it, branch chore/require-db-password). Q-005 now says Oracle Cloud. The Romanian description is saved verbatim in `CONTEXT.md`.
What I did with it: the plan for the Oracle Cloud deploy (domain, HTTPS, production redirect URI, backups) is still to be written. DECISIONS.md was left as it is, as asked.

## 2026-11-17 · Default passwords removed, Google-only sign-in recorded
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: remove the pgAdmin password and the Postgres placeholder from the history and from .env.example; record that sign-in is Google only (no password hashing) and that deploy is on Vercel.
What I got: `.env.example` and the pgAdmin fallback in `docker-compose.yml` cleaned on branch chore/remove-default-passwords (1535bc9). The history was rewritten in a separate mirror clone with git-filter-repo; the secrets are gone from all branches and tags. Ledger: D-013 (Google-only sign-in, approved), Q-005 answered (Vercel).
What I did with it: the rewritten history is not pushed yet, because a force push needs the owner's go. The Vercel answer raises a plan item: the Compose stack, nginx gate and Python backend do not run on Vercel as they are now.

## 2026-11-17 · Frontend file tree refactor (issue #4)
Tool: Claude Code (Haiku 5.5), /plan then /build
What I asked: pages/ with role subfolders, components/ for reusable parts (page template, buttons, the toggle), styles/ for the design and component CSS.
What I got: pages/{shared,student,professor,admin}; components/ (SSI page head, header, language and theme toggles, footer, toast, app entry point); styles/ split per component plus utilities.css and motion.css; inline styles replaced with classes; nginx gate rewritten for the new paths; architecture docs and a Frontend structure section.
What I did with it: committed on refactor/frontend-structure (6e5570c, "Closes #4"). Checked that the 12 pages render byte-identical screenshots before and after. Not pushed; the push was blocked by the permission check.

## 2026-11-17 · RO | EN interface with a language toggle
Tool: Claude Code (Haiku 5.5), /plan then free prompt
What I asked: every visible text in Romanian and English, a RO | EN toggle top right, the language follows the browser, remembered in localStorage, no page reload on switch, and a project rule to run tests and add i18n keys after each feature.
What I got: frontend/i18n/ with a runtime and ro.js / en.js dictionaries (340 keys each); a key test in backend/tests/test_i18n.py; the toggle in the header; the AGENTS.md rule.
What I did with it: pushed and merged as PR #3. Decisions D-011 and D-012 recorded. The test for the 12 pages' text still needs review by a Romanian speaker.

## 2026-11-17 · Stack restarted after the containers stopped
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: "still not working" after a failed start.
What I got: diagnosis that the database was empty and `create_all` ran before the migrations; ran `alembic upgrade head` on the dev database.
What I did with it: no code change in this step. Led to the next entry.

## 2026-11-16 · Startup runs migrations, startup hook removed
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: make `docker compose up --build` rebuild the tables.
What I got: removed `create_all` from `backend/app/main.py` (it broke D-002); the backend command runs `alembic upgrade head` before uvicorn.
What I did with it: kept as uncommitted work; the owner committed it to main afterwards. The down -v path was not run in the session because the permission check blocked deleting the volume.

## 2026-11-16 · Backend crash fixed: typo, wrong import, table names
Tool: Claude Code (Haiku 5.5), free prompt
What I asked: check the docker backend logs, there are errors; then keep the plural table names and fix the calls.
What I got: fixed `_tablename__` typo, the `app.database` import (now `app.db`), foreign keys pointing to the new plural names, and a new Alembic revision renaming six tables.
What I did with it: the owner committed the changes to main. One existing test still asserts the singular table names; it is waiting for approval to change.

## 2026-11-16 · Google sign-in with the invitation rule
Tool: Claude Code (Sonnet 5.5), /plan then /build
What I asked: Google OAuth login with the bouncer rules (university domain auto-provisioned as STUDENT, other accounts need an invitation); login page, logout, role label, admin link; nginx gate for every page.
What I got: `/auth/login`, `/auth/callback`, `/auth/me`, `/auth/admin`, `/auth/logout`; the `invitation` table and `user.google_sub`; an nginx gate using `auth_request`; the login page built from the approved mock.
What I did with it: merged as PR #2. D-009, D-010 and C-002 recorded; Q-007 answered by this work. The real Google round-trip worked on the owner's account.

## 2026-11-11 · Scheduling schema: models and migration
Tool: Claude Code (Sonnet 5.5), /plan then /build
What I asked: SQLAlchemy models and an Alembic migration for users, groups, classrooms, activities and exceptions; an overlap-check approach.
What I got: a plan with seven open questions, then the models, the migration (with a generated int4range column and a GiST index), and six tests.
What I did with it: merged as PR #1. Decisions D-006 to D-008 recorded; Q-008 opened for the semester setup.
