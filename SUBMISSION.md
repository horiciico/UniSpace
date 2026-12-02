# SUBMISSION · UniSpace · Orar + rezervare săli pentru univsrsitate

- Autor: `POP HORIA` · Proiect: `P11`
- Live URL: https://unispace-ulbs.duckdns.org
- Repo: https://github.com/horiciico/UniSpace
- Conturi de test: Parolele nu se scriu în repo (regula din `AGENTS.md`). Adminul intră cu formularul „Acces administrator” de pe `/login` (perechea `ADMIN_USERNAME` / `ADMIN_PASSWORD` din `.env`). Studentul, profesorul și organizația studențească intră doar cu Google (rolul vine din adresa de email), așa că un evaluator nu le poate folosi pe live fără conturi Google. Pentru ele: rularea locală și testele e2e, mai jos.
    
    *Studentul * - se poate loga doar cu contul de `@ulbsibiu.ro`
    
    *Profesorul* - se poate loga cu contul de `@ulbsibiu.ro`, sau un cont extern, cu conditia ca acesta sa fie deja inregistrat ca profesor la ULBS
    
    *Adminul* - se conecteaza cu o pereche de credentiale, disponibile la cerere
    
    *Reprezentant al unei organizatii studentesti* - se poate autentifica doar printr-un link de inscriere trimis de catre admin
- Rulare locală: `cp .env.example .env`, apoi `docker compose up --build` (README, „Run locally”)
- Comanda de teste: `node scripts/test-all.mjs` (backend, ETL și frontend; raport în `output/test-report.md`). End-to-end, separat: `cd e2e && npm ci && npx playwright test`
- Client real: Asociația studenților BiT, voluntar intervievat pe 2026-11-25 (`INTERVIEW.md`). Un singur interviu; nu am interviu cu secretariatul.
- Variabile:
  - Facultăți: orarul se importă pentru toate facultățile ULBS (Q-011). Inventarul de teren acoperă **10 săli** din 2 facultăți, Inginerie și Științe Socio-Umane (`FIELD.md`).
  - Module de rezervare: 08:00–21:10 (confirmat în `INTERVIEW.md`, întrebarea 5).
  - Lanț de priorități: 5 niveluri, curs > examen > activitate oficială > organizație studențească > student (D-035).
  - Termen de răspuns la bump: **nu există** (D-037, vezi mai jos).
  - Structura semestrului: perioade academice pe facultate, setate de admin (D-028).

## Self-check Definition of Done

| Item DoD | Status | Dovadă |
|---|---|---|
| Orarul real e pe live; o grupă reală își vede săptămâna curentă corect (verificat cu 2 colegi) | OK | Importul din feed-ul ULBS: `etl/schedule/` (`download.py`, `loader.py`), `etl/schedule/tests/` (12 fișiere). Afișarea pe grupă: `backend/tests/test_timetable_api.py`, `backend/tests/test_occurrences.py`, `frontend/tests/unit/timetable*.test.js`. Aplicația rulează pe live (Caddyfile, `.github/workflows/deploy.yml`). |
| „Săli libere acum” e corect pentru cele 12 săli inventariate | PARTIAL | Logica: `backend/tests/test_timetable_api.py` (`test_free_at_a_moment_is_blocked_by_a_running_course`, `test_free_now_is_refused_outside_the_booking_hours`, 33 de teste „free” în `backend/tests/`), `e2e/tests/10-free-rooms-and-language.spec.ts`. **Inventarul are 10 săli, nu 12**: `FIELD.md`, `backend/scripts/rooms_inventory.json`, încărcat de `backend/app/room_seed.py` (`backend/tests/test_room_seed.py`). Sălile din afara inventarului au atribute estimate (afișate „estimat”), nu măsurate. |
| Bump-ul cu propunere alternativă funcționează, cu teste pe priorități | OK | Motorul, planul, commit-ul și emailurile: `backend/tests/test_bump_engine.py` (37), `test_bump_api.py` (20), `test_bump_commit.py` (14), `test_bump_emails.py` (8), `test_priority.py` (3). Pe browser real: `e2e/tests/04-bump-cascade.spec.ts`, `07-exams-and-admin-bumps.spec.ts`. Regulile: D-035, D-036, D-037. **Lipsește termenul de răspuns**: sala alternativă se aplică pe loc, iar proprietarul primește email și poate anula (D-037 a respins explicit termenul din brief). Lanțul de priorități a fost stabilit din cerintele proiectului, nu a fost validat cu secretariatul. |
| iCal-ul se importă fără erori în Google Calendar | OK | `backend/app/ical.py`, `backend/app/routers/calendar.py` (C-013), `backend/tests/test_calendar_ical.py` (22 de teste: fus orar București peste schimbarea orei, UID-uri stabile, paritate, ore anulate și mutate, feed public cu token, D-040) |
| Raportul parserului arată ce linii din orar nu au putut fi interpretate | OK | `etl/summary.py` (`unread_entries` și lista cu fișier, id, disciplină, motiv), `etl/schedule/tests/test_loader.py::test_bad_entries_are_unparsed_with_a_reason`, `etl/schedule/tests/test_loader_safety_db.py:154`. Se vede în pagina de admin, la „Data import”: `frontend/js/pages/admin-import.js`, test `frontend/tests/unit/admin-import.test.js` („lists every skipped or failed item”). |

## Ce nu am terminat și de ce

- **Inventarul de teren are 10 săli în loc de minimum 12** (`FIELD.md`).
- **Istoricul modificărilor de orar nu are pagină.** Pagina „Modificări” era o machetă cu date fictive și a fost scoasă (întrebarea Q-024 din `docs/agents/OPEN-QUESTIONS.md`). Ce există: mutarea și anularea unei singure apariții (`backend/app/moves.py`, D-016, D-026), orarul care arată apariția mutată, emailul către grupa afectată (D-037, regula 8, `backend/tests/test_bump_emails.py`) și anunțurile (C-014). Nu există o listă „era → acum, cine a schimbat”.
- **Un singur interviu, cu un voluntar al unei asociații studențești** (`INTERVIEW.md`). Brief-ul cere și secretariatul, insa am considerat ca rasounsurile oferite sunt suficiente pentru stabilirea regulilor de functionare.
- **Nu există termen de răspuns la bump** (vezi tabelul). A fost o decizie, D-037 („Rejected”), dar se abate de la brief.
- **Cifre de la ultima rulare completă a testelor, pe `main`:** backend 730, ETL 187, frontend 819 (acoperire 100% pe ramuri), end-to-end 63.

## Cum verifici twist-ul (priorități și bump) în 2 minute

Pe live nu se poate fără conturi non-admin (vezi „Conturi de test”). Pe un calculator cu Docker:

1. `docker compose run --rm backend pytest tests/test_bump_engine.py tests/test_bump_api.py -q` (plan, priorități, sală alternativă, anulare când nu mai e loc).
2. `cd e2e && npm ci && npx playwright test tests/04-bump-cascade.spec.ts --headed` (browser real, pe un stack separat, port 8081).
3. Scena „a cascade with a relocation”: profesorul mută o oră peste slotul unui examen; planul arată înainte de confirmare că examenul trece în B201, iar rezervarea „Club de dezbateri” se mută în altă sală. Ordinea priorităților se vede în acel plan.
4. Scena „a booking with nowhere left to go is cancelled”: rezervarea unui student fără sală alternativă se anulează, iar proprietarul e anunțat.
