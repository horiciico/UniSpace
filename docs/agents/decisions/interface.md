# Decisions · Interface

> Entries of `DECISIONS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../DECISIONS.md`](../DECISIONS.md).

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
