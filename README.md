# UniSpace

UniSpace is a timetable and room-booking platform for a university faculty: students, teaching staff, student organizations and administrators. It imports the real ULBS timetable, shows it by group, professor and room (with the right odd or even week), finds free rooms, and lets people request rooms with admin approval and clear priorities.

Live: https://unispace-ulbs.duckdns.org (sign in with Google; the admin has its own form)

## What works today

- **Timetable** by group, professor or room, for any week, with odd/even parity, holidays and exam sessions per faculty. Students and professors also get a **My schedule** tab (a student's saved group, a professor's own classes). The grid links to a room's timetable and to booking it.
- **Free rooms**: free now, or free in a chosen interval of whole modules, with filters (seats, projector, boards).
- **Room bookings**: any signed-in user requests a room, conflicts are checked when they ask, and an admin approves or rejects with a message. Owners can cancel. An admin's own booking is approved at once.
- **Priorities and bumping**: five levels (course, exam, official faculty activity, student organization, student). A higher level can take a slot from a lower one. The whole chain is planned first as a dry run, shown to the person confirming, and committed only if it resolves. Every bumped booking gets an equivalent room, or is cancelled when none is left, and its owner gets an email.
- **Professors** move one occurrence of a class (it takes effect at once and blocks on conflicts) and schedule or cancel their own exams.
- **Announcements** per subject and group (cancelled class, room changed, and so on), visible in the app and sent by email; some are created automatically.
- **Calendar export**: a download and a stable subscription link per group, room or professor (iCal, Europe/Bucharest, stable UIDs).
- **Admin**: pending requests, booking history, room attributes (projector, boards, access notes, bookable or not), users and invitations, the academic calendar per faculty, and the timetable data import with its report of what could not be read.
- **Home page**: what each role needs at first glance. A student or professor sees today's classes, their last 5 booking requests, free rooms and announcements; a student organization sees its last 5 requests and free rooms; an admin sees the pending requests and three counts.
- **Profile**: a student picks a faculty and a group at the first sign-in and can change them later.
- Romanian and English, light and dark themes, a page background picture, and a footer with the links of the user's role.

## Known gaps

- **No history page for one-off changes.** The placeholder Changes page was removed (Q-024). Moves and cancellations show in the timetable and are announced by email, but cannot be listed afterwards.
- A bumped booking gets its replacement room at once. There is **no response deadline** and no automatic move after one (D-037).
- iCal feeds are covered by tests but have **not been imported** into Google Calendar or Apple Calendar by hand.
- The field inventory has **10 rooms** (`FIELD.md`). Other rooms have estimated attributes, shown as estimates.
- Open questions are listed in `docs/agents/OPEN-QUESTIONS.md` (Q-022, Q-023).

## Stack and architecture

Python 3.12 and FastAPI, SQLAlchemy 2 and Alembic, PostgreSQL 16, plain HTML/CSS/JavaScript served by nginx (no build step), everything in Docker Compose. Tests: pytest, Vitest (jsdom) and Playwright.

```text
browser ──> frontend (nginx :8080) ──> backend (FastAPI :8000) ──> db (PostgreSQL)
              │  checks the session        │
              │  before each page          └── Alembic migrations
              └── clean URLs, /api/ and /auth/ proxy

production: Caddy (HTTPS) ──> frontend
ETL (on demand): downloads the ULBS timetable and professors ──> db
```

### Repository layout

```text
backend/        FastAPI app (app/, routers/), Alembic migrations, tests, seed scripts
etl/            timetable and professors import (schedule/, professors/), with tests
frontend/       pages/ by role, components/, styles/, js/, i18n/ (ro, en), unit tests (tests/)
e2e/            Playwright specs and helpers, with their own Compose stack
infra/nginx/    routing, session gates, proxy to the backend
data/           files the ETL downloads
scripts/        test-all.mjs (all suites), seeders
docs/agents/    decisions, patterns, contracts and open questions (the project ledger)
docs/design/    design rules, registry, mocks and screenshots
docker-compose*.yml, Caddyfile, .env.example
FIELD.md        inventory of rooms collected on site
INTERVIEW.md    interview with a student organization
```

## Run locally

Needs Docker with Docker Compose, and a Google OAuth web application for the local callback URL (for sign-in with Google).

```bash
cp .env.example .env
```

Set at least these values in `.env` (never commit it):

```dotenv
POSTGRES_PASSWORD=choose-a-local-password
PGADMIN_DEFAULT_PASSWORD=choose-a-local-password
GOOGLE_WEB_CLIENT_ID=your-google-client-id
GOOGLE_WEB_CLIENT_SECRET=your-google-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8080/auth/callback
SESSION_SECRET_KEY=generate-a-long-random-secret
ADMIN_USERNAME=choose-an-admin-name     # optional: the admin sign-in form (D-021)
ADMIN_PASSWORD=choose-an-admin-password # leave both empty to turn it off
```

By default email is only logged to the console (`EMAIL_BACKEND=console`); set `EMAIL_BACKEND=smtp` and the `SMTP_*` values to send it. `ULBS_SCHEDULE_URL` and `APP_BASE_URL` are explained in `.env.example`.

```bash
docker compose up --build
```

| Service | Port | Purpose |
|---|---:|---|
| Frontend | `8080` | UniSpace web pages |
| Backend | `8000` | FastAPI service (`/health`) |
| PostgreSQL | `5433` | Host access to the database |
| pgAdmin | `8090` | Local database administration |

Open http://localhost:8080. The admin can sign in with the form on the login page. Other roles sign in with Google.

### Load the timetable

The import runs as a Compose profile, one import at a time, and every run is recorded and reported (also in the admin's Data import tab):

```bash
docker compose --profile etl run --rm etl                  # all faculties: sync, download, load
docker compose --profile etl run --rm etl --faculty sti    # one faculty
docker compose --profile etl run --rm --entrypoint sh etl -c "alembic upgrade head && python -m etl.professors.cli"   # professors
```

Nothing is deleted by an import: a class that leaves the feed is cancelled and kept (D-032), and a faculty that would lose more than 10% of its classes is held until it is allowed with `--allow-cancel CODE`.

Room attributes (projector, boards, access) come from the field inventory:

```bash
docker compose run --rm backend python scripts/seed_room_attributes.py          # dry run
docker compose run --rm backend python scripts/seed_room_attributes.py --apply  # writes
```

## Tests

```bash
node scripts/test-all.mjs              # backend, ETL and frontend; report in output/test-report.md
node scripts/test-all.mjs backend      # one suite: backend | etl | frontend
python3 docs/agents/tools/ledger-lint.py   # the ledger
```

The frontend suite has a 100% coverage gate (branches included) and runs Biome and the type check. Run commands through Docker, as above, so the environment matches the repository's.

### End-to-end tests

Playwright drives a real browser against a separate, throwaway stack (`docker-compose.e2e.yml`, frontend on port 8081, database in memory). It never touches the development database, reads no `.env` and sends no email. It needs Docker, and Node 24 on the host:

```bash
cd e2e
npm ci
npx playwright install chromium   # first time only
npm run test:e2e                  # headless
npm run test:e2e:headed           # with a visible browser, slowed down to be watched
npm run test:e2e:ui               # step by step, in Playwright's interface
```

Each test starts from the dataset of `backend/scripts/seed_e2e.py`, dated from the current week. A headed run waits 800 ms before each action; set `E2E_SLOWMO` (milliseconds, `0` for full speed) to change that. Running the specs rewrites the screenshots in `docs/design/screens/`.

GitHub Actions runs the backend, ETL, frontend and end-to-end suites and the ledger lint on every push and pull request. A push to `main` deploys to the Azure VM over SSH (`.github/workflows/deploy.yml`).

## Authentication and roles

Google sign-in starts at `/auth/login` and gives a signed, HttpOnly session cookie (8 hours). nginx checks that session before it serves any page; `/admin/` also needs the admin role.

- **Professor**: the Google address is in the professors table loaded from the ULBS site (D-020).
- **Student**: any other `@ulbsibiu.ro` address.
- **Student organization** and **admin**: set by an admin, or by an invitation by email (D-025). Student organizations are not detected from the address.
- The admin can also sign in with the `.env` form (D-021).
- A first-time student chooses a faculty and a group (D-022).

## Scheduling model

- A class is stored once as a rule (day, module, room, groups, parity 0 all / 1 odd / 2 even) with **exceptions** for single occurrences, not one row per week. Expanding a week is tested (D-014, D-016).
- Each faculty has its own calendar of teaching, exam session and holiday periods; periods set for all faculties are the default (D-028). Teaching uses the 90-minute ULBS modules (08:00 to 21:10); exam sessions use half hours (D-030).
- Clash checks (booking, move, exam and the admin's list of timetable overlaps) are tested on partial overlaps and on different parities (D-033).
- Bookings and bumps follow D-023, D-035, D-036 and D-037. The contracts of the API are in `docs/agents/CONTRACTS.md`.

## Documentation

- `AGENTS.md`: how work is done here: the gate for changing approved entries, tests first, definition of done.
- `CONTEXT.md`: approved vocabulary and the product brief.
- `docs/agents/`: `ARCHITECTURE.md`, `DECISIONS.md`, `PATTERNS.md`, `CONTRACTS.md`, `OPEN-QUESTIONS.md` (indexes; the entries are in topic files next to them).
- `docs/design/`: `DESIGN.md` (tokens, guardrails), `registry.yaml`, `mocks/`, `screens/`.
- `AI_LOG.md`: the prompts that changed this repo.
- `FIELD.md` and `INTERVIEW.md`: the room inventory and the stakeholder interview.

## Contributing

Keep changes small and aligned with the approved entries in `docs/agents/`. For frontend changes, add every new visible text to both `frontend/i18n/ro.js` and `frontend/i18n/en.js`. Add or update focused tests, then run `node scripts/test-all.mjs` before calling a feature complete. Do not put credentials, `.env` or production secrets in the repository.
