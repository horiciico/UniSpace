# Open questions · Schedule and import

> Entries of `OPEN-QUESTIONS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../OPEN-QUESTIONS.md`](../OPEN-QUESTIONS.md).

## Q-011 · Does the app store all nine faculties, or only `dre`?
- **Status:** answered
- **Answer (user, 2026-11-19):** Build it at university level. The frontend lets the user choose the faculty whose schedule they want to see.
- **Blocks:** the `faculties` table, and the `faculty_code` on rows that belong to a faculty.
- **Who answers:** the user

## Q-012 · Does a permanent rule change go through a request table, or does the admin edit directly?
- **Status:** answered
- **Answer (user, 2026-11-19):** Build the table (`rule_change_requests`).
- **Blocks:** the request flow for permanent changes.
- **Who answers:** the user

## Q-013 · What does the ULBS schedule JSON look like (row per course or per occurrence, id types)?
- **Status:** answered
- **Parity mapping (user, 2026-11-19, confirmed):** `parity` 0 = ALL (every week), 1 = ODD (odd weeks only; week 1 of the academic year is odd), 2 = EVEN (even weeks only).
- **Blocks:** the parser, the unique constraint on `external_id`, and the types of `external_id`. The structure is to be discovered from the schedule JSON files in Step 2.
- **Who answers:** the user, together with the JSON files. The user said: "we will discover together."
- **Answer (user, 2026-11-22, confirmed the proposed answer):** one row per ULBS entry per study formation, with `timeSlots` as a list (0 to 6 slots; contiguous runs are merged, gaps stay open). The `id` is unique within a faculty file but not across files (560 ids repeat with different content), so the loader does not use it as a key. It keys each row on (room, day, parity, start, end), hashed to 40 characters, and keeps the ULBS id only in the report. Ids are integers; room `roomId` is a UUID; `studyFormation.id` is an integer. Parity values 0, 1, 2 as in D-014.
- **Confirmed:** 2026-11-22
