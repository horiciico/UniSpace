# Open questions · Project

> Entries of `OPEN-QUESTIONS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../OPEN-QUESTIONS.md`](../OPEN-QUESTIONS.md).

## Q-001 · What does UniSpace do, and who uses it?
- **Status:** answered
- **Answer (user, 2026-11-19):** The description in `CONTEXT.md` (the project brief, Romanian, verbatim from the course) is the definition. Its summary: a timetable and room-booking platform for the faculty, with priority-based bumping (course > exam > official faculty activity > student organization > student).
- **Blocks:** the domain models and the first feature, the terms in CONTEXT.md, and any user-facing screen.
- **Who answers:** the user (product owner)

## Q-002 · Which branches and version scheme does the release use?
- **Status:** answered
- **Answer (user, 2026-11-22):** `main` is the default branch and the one used for releases and deploys.
- **Answer (user, 2026-12-01):** versions are `v<n>/<yy>`: `v1/26` is the first version of 2026.
- **Blocks:** the version source and the changelog in AGENTS.md section 5 (not written yet).
- **Who answers:** the user

## Q-003 · How are UI screenshots taken for review?
- **Status:** answered
- **Answer (user, 2026-11-24):** browser screenshots are allowed for review now that there is a frontend and an end-to-end flow. The method (the proposal was a headless browser run against the nginx frontend, for example Playwright) is not confirmed; the tool is still to be chosen.
- **Blocks:** nothing now that the answer is in. The tool choice is open within the screenshot step.
- **Who answers:** the user

## Q-004 · Is there a design board (Claude Design) or Figma for the UI?
- **Status:** answered
- **Answer (user, 2026-11-19):** No design board and no Figma. The UI is designed freely (the user says "we are freestyling").
- **Blocks:** the design source in docs/design/DESIGN.md and confirmation of new screens.
- **Who answers:** the user

## Q-005 · Where and how is the platform deployed?
- **Status:** answered
- **Answer:** Oracle Cloud (the user, 2026-11-17; replaces the earlier Vercel answer). A VM there can run the Compose stack as it is. The deploy plan still needs a domain, HTTPS, the Google redirect URI for production, and backups.
- **Note (user, 2026-12-01):** the first deploy is a demo, to be as useful as possible. The host is still being decided by price; the wanted domain is unispace.ro, not yet obtained.
- **Blocks:** a production compose setup, secrets handling in production, and the deploy steps in AGENTS.md section 5.
- **Who answers:** the user

## Q-006 · Which lint and type-check tools should run?
- **Status:** answered
- **Answer (user, 2026-11-25):** Backend uses `ruff` (lint + format) and `mypy` (`backend/pyproject.toml`). Frontend uses `@biomejs/biome` and TypeScript `checkJs` (`frontend/biome.json`, `frontend/jsconfig.json`). Both are wired into `scripts/test-all.mjs` and `.github/workflows/tests.yml`.
- **Blocks:** nothing now.
- **Who answers:** the user
