# Contracts — UniSpace

<!-- graffino-agentic:begin v1 -->
> Promises across a boundary. **Provided:** this repo owns the contract; the text
> lives here only. **Consumed:** a link to the provider's entry plus the fields this
> repo relies on. **External:** what we rely on from a third-party service.
> Changing a provided contract is a PROPOSAL (AGENTS.md → The gate) and the plan
> lists the consumers' files too. Status: `approved` · `proposed` · `superseded-by`.
<!-- graffino-agentic:end -->

## Index
### [Admin and calendar](contracts/admin-and-calendar.md)
- C-008 · Admin users and invitations API (/api/admin/users, /api/admin/invitations) · provided
- C-012 · Admin data import API (/api/admin/data-import) · provided
- C-010 · Academic calendar API (/api/academic-periods, /api/admin/academic-periods) · external
- C-013 · Calendar export and feed API (/api/calendar/*) · external
- C-014 · Announcements API (/api/announcements) · external

### [Core](contracts/core.md)
- C-001 · GET /health · provided
- C-002 · Auth routes (Google sign-in and admin sign-in) · provided
- C-004 · PUT /api/me/study-profile · provided

### [Professors](contracts/professors.md)
- C-009 · Professor's own timetable, movable activities and availability (/api/professors/me/*) · provided
- C-011 · Professor's subjects and exam scheduling (/api/professors/me/subjects, /me/exams) · provided

### [Timetable and rooms](contracts/timetable-and-rooms.md)
- C-003 · Timetable and free-room API (/api/*) · provided
- C-005 · Room bookings API (/api/bookings) · provided
- C-006 · Admin booking review API (/api/admin/bookings) · provided
- C-007 · Admin room attributes API (/api/admin/classrooms) · provided

---

## Consumed

None yet.

## External

### PostgreSQL 16 · database
- **Interface:** the `postgres:16-alpine` image; SQL over the psycopg 3 driver.
- **We rely on:** a database at host `db`, port 5432, with the name, user and password from `.env`.
- **Known quirks:** none recorded.
- **Evidence:** docker-compose.yml (service `db`), backend/app/db.py:7

### nginx 1.27 · frontend server
- **Interface:** the `nginx:1.27-alpine` image serving files from `/usr/share/nginx/html`.
- **We rely on:** static file serving of `frontend/` on port 80 inside the container.
- **Known quirks:** none recorded.
- **Evidence:** docker-compose.yml (service `frontend`)
