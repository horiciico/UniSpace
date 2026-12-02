# Open questions — UniSpace

<!-- graffino-agentic:begin v1 -->
> Unknowns. Work that depends on an open question is out of scope until it is
> answered. Only the user answers; an agent never answers by guessing. An agent may
> write a `Proposed answer` the evidence supports; the question stays
> `investigating` until the user confirms it.
> Answered entries stay, with the answer and date, and usually become a D- or PATTERN-.
<!-- graffino-agentic:end -->

## Index
- Q-022 · Should a student also see the announcements of the groups whose classes they attend?
- Q-023 · Should scheduling an exam email the students of its groups?
- Q-024 · Should one-off changes (moves and cancellations) get a history page?

### [Auth and users](questions/auth-and-users.md)
- Q-007 · How do users sign in (university account, password, or both)? · _answered_
- Q-009 · How does a university (@ulbsibiu.ro) user get a role above STUDENT? · _answered_
- Q-015 · Where do the professors and their emails come from? · _answered_
- Q-016 · Two professor ids share one email: which record is kept? · _answered_

### [Project](questions/project.md)
- Q-001 · What does UniSpace do, and who uses it? · _answered_
- Q-002 · Which branches and version scheme does the release use? · _answered_
- Q-003 · How are UI screenshots taken for review? · _answered_
- Q-004 · Is there a design board (Claude Design) or Figma for the UI? · _answered_
- Q-005 · Where and how is the platform deployed? · _answered_
- Q-006 · Which lint and type-check tools should run? · _answered_

### [Rooms and calendar](questions/rooms-and-calendar.md)
- Q-008 · How is the semester customized (holidays, breaks, inverted-parity weeks)? · _answered_
- Q-010 · Which days and rooms can an admin mark as off limits, and how is that stored? · _answered_
- Q-014 · Is a day-level off-limits mark for the whole university or for one faculty? · _answered_
- Q-017 · Should a cancelled or moved occurrence still block a room in the free-room search and in booking? · _answered_
- Q-018 · Does a move of an occurrence to another room need to block that room? · _answered_
- Q-019 · Should Free now and the Move dialog use the hourly grid in an exam session? · _answered_
- Q-020 · May a professor move a class into an exam session? · _answered_
- Q-021 · What does a replacement require when the current room has no known capacity? · _answered_

### [Schedule and import](questions/schedule-and-import.md)
- Q-011 · Does the app store all nine faculties, or only `dre`? · _answered_
- Q-012 · Does a permanent rule change go through a request table, or does the admin edit directly? · _answered_
- Q-013 · What does the ULBS schedule JSON look like (row per course or per occurrence, id types)? · _answered_

---

## Q-022 · Should a student also see the announcements of the groups whose classes they attend?
- **Status:** open
- **Found (2026-12-02):** an announcement (C-014, D-041) is visible to a student only if it is for their own study formation. A student also attends classes of other groups (the year course linked by D-039), and announcements for those groups are not shown to them.
- **Blocks:** nothing now; announcements follow the student's study formation only.
- **Who answers:** the user

## Q-023 · Should scheduling an exam email the students of its groups?
- **Status:** open
- **Found (2026-12-02):** moving a class, cancelling an exam and a bump email the students affected, but scheduling an exam does not. The exam does create an announcement (C-014), which sends no email of its own.
- **Blocks:** nothing now; scheduling an exam sends no email.
- **Who answers:** the user

## Q-024 · Should one-off changes (moves and cancellations) get a history page?
- **Status:** open
- **Found (2026-12-03):** the course brief asks for timetable changes "with history and a notification to the subscribed group". The notification exists (emails, announcements, D-037 rule 8). The "Changes" page was only a mock-up with typed-in rows and no data behind it, and was removed. No endpoint lists the one-off changes (`activity_exceptions`, D-016) with what they were, what they are and who made them.
- **Blocks:** nothing now; a change shows in the timetable and is announced, but cannot be listed afterwards.
- **Who answers:** the user
