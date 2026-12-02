# Decisions · Platform

> Entries of `DECISIONS.md` on this topic. IDs, statuses and text are unchanged; the index is in [`../DECISIONS.md`](../DECISIONS.md).

## D-001 · Backend is Python 3.12 with FastAPI
- **Status:** approved
- **Date:** 2026-11-11
- **Rule:** The backend is a FastAPI application in `backend/app/`. HTTP endpoints are FastAPI routes.
- **Why:** The user chose Python with FastAPI for the backend.
- **Rejected:** none stated
- **Evidence:** backend/app/main.py:5, backend/requirements.txt
- **Source:** user · confidence high
- **Confirmed:** 2026-11-12

## D-002 · Database is PostgreSQL; schema changes go through Alembic migrations
- **Status:** approved
- **Date:** 2026-11-11
- **Rule:** The database is PostgreSQL. Every schema change is an Alembic revision in `backend/alembic/versions/`. The app never creates tables at runtime.
- **Why:** The user chose PostgreSQL with Alembic. Revisions keep schema changes reviewable and reproducible.
- **Rejected:** none stated
- **Evidence:** backend/alembic.ini, backend/alembic/env.py, backend/app/db.py:9
- **Source:** user · confidence high
- **Confirmed:** 2026-11-26

## D-003 · Frontend is plain HTML, CSS and JavaScript
- **Status:** approved
- **Confirmed:** 2026-12-02
- **Date:** 2026-11-11
- **Rule:** The frontend is static HTML, CSS and JS in `frontend/`, served by nginx.
- **Why:** The user chose the usual HTML, CSS and JS for the frontend.
- **Rejected:** none stated
- **Evidence:** frontend/pages/shared/index.html, docker-compose.yml (service `frontend`)
- **Source:** user · confidence medium
- **Owner note:** The user named no framework or bundler, so this entry assumes none. Confirm, or name the tool to add.

## D-004 · The local stack runs in Docker Compose
- **Status:** approved
- **Date:** 2026-11-11
- **Rule:** The database, backend and frontend run as containers defined in `docker-compose.yml`. The backend image is built from `backend/Dockerfile`.
- **Why:** The user asked for containerization with Docker Compose.
- **Rejected:** none stated
- **Evidence:** docker-compose.yml, backend/Dockerfile
- **Source:** user · confidence high
- **Confirmed:** 2026-11-12

## D-005 · Configuration comes from the environment; .env is never committed
- **Status:** approved
- **Date:** 2026-11-11
- **Rule:** Settings are read from environment variables. `DATABASE_URL` is read in `backend/app/config.py`. Local values and secrets live in `.env`, which git ignores. `.env.example` lists the names.
- **Why:** Credentials must stay out of the repository. Compose reads them from `.env`.
- **Rejected:** none stated
- **Evidence:** backend/app/config.py:4, docker-compose.yml (env_file), .env.example, .gitignore
- **Source:** code · confidence high
- **Confirmed:** 2026-11-12

## D-006 · Primary keys are UUIDs; enums are native PostgreSQL enums
- **Status:** approved
- **Date:** 2026-11-12
- **Rule:** Every table has a `uuid` primary key defaulting to `gen_random_uuid()`. Enumerated columns use native PG enum types (SQLAlchemy `Enum`).
- **Why:** The user chose UUIDs so imported and booked rows cannot collide on ids.
- **Rejected:** integer keys
- **Evidence:** backend/app/models/*.py, backend/alembic/versions/20261111_84fcf3042b4d_scheduling_schema.py
- **Source:** user · confidence high
- **Confirmed:** 2026-11-26

## D-008 · day_of_week is an integer 1 to 7, Monday = 1
- **Status:** approved
- **Date:** 2026-11-12
- **Rule:** `activity.day_of_week` is a SmallInteger 1-7 (ISO, Monday = 1), enforced by a CHECK. Python's `date.weekday()` is 0-6, so use `isoweekday()`.
- **Why:** The user asked for a simple integer 1-7.
- **Rejected:** 0-6, a DB enum
- **Evidence:** backend/app/models/activity.py
- **Source:** user · confidence high
- **Confirmed:** 2026-11-12

## D-018 · Frontend unit tests use Vitest and jsdom, as dev-only tools; the app stays plain files
- **Status:** approved
- **Date:** 2026-11-23
- **Rule:** The frontend stays plain HTML, CSS and JavaScript with no framework and no bundler (D-003). Its unit tests use Vitest (the test runner of the Vite family) with jsdom. Both are devDependencies in `frontend/package.json`, run only in the `frontend-test` compose service (profile `test`), and are never loaded by a page. nginx serves the same files as before.
- **Why:** The user asked for unit tests with full coverage of the browser scripts, using Vite. Vitest is Vite's own test runner, so no bundler is added to the app.
- **Rejected:** a bundler or framework for the app; a browser-only test run without a DOM library.
- **Evidence:** frontend/package.json, frontend/vitest.config.js, frontend/tests/, docker-compose.yml (service `frontend-test`), docs/agents/ARCHITECTURE.md (Unit tests)
- **Source:** user · confidence high
- **Confirmed:** 2026-11-23

## D-038 · End-to-end tests use Playwright, on the host, with their own Compose stack
- **Status:** approved
- **Date:** 2026-12-01
- **Rule:** End-to-end tests use Playwright (Chromium) in `e2e/`, as a dev-only tool that no page loads, and run on the host. Their stack is `docker-compose.e2e.yml`, with its own throwaway database whose name ends in `_e2e`; it never reads `.env` and never sends real email. They run as a separate CI job, not in `scripts/test-all.mjs`. This is an exception to D-004 (one compose file) and to "run the tools through docker compose" (AGENTS.md).
- **Why:** The user journeys are too many to test by hand, and the headed and UI modes need a browser on the host (user, 2026-12-01; issue #48).
- **Rejected:** Cypress; a test-login endpoint in the app; running against the development database.
- **Evidence:** issue #48
- **Source:** user · confidence high
- **Confirmed:** 2026-12-01
