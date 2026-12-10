# Smart Lost & Found Management System

FastAPI + SQLAlchemy + SQLite backend, React frontend (later phases).

## Run backend without Docker
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt   # runtime + test packages
cp .env.example .env
uvicorn app.main:app --reload
```
Open http://localhost:8000/docs  ·  Health: http://localhost:8000/api/health

## Run tests
```bash
cd backend && pytest -v
```

## Gmail SMTP setup (OTP emails)
1. Google Account -> Security -> turn ON 2-Step Verification
2. Security -> App passwords -> create one (name: LostFound) -> copy the 16-char password
3. In `backend/.env` set:
```
EMAIL_BACKEND=smtp
SMTP_USER=yourname@gmail.com
SMTP_PASSWORD=<16-char app password>
```
Normal Gmail password will NOT work. Keep `EMAIL_BACKEND=console` while developing (OTP prints in terminal).

## Phase 2 endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | /api/categories | category list |
| POST | /api/reports/lost | submit lost report (multipart, optional `image`), sends OTP |
| POST | /api/reports/lost/{code}/otp/verify | body `{"code":"123456"}` |
| POST | /api/reports/lost/{code}/otp/resend | new OTP (60s cooldown) |
| POST | /api/reports/found | submit found report (no OTP) |
| GET | /api/reports/track/{code} | public tracking (email masked) |

## Admin (Phase 3)
Only ONE admin account exists (no signup, no extra roles). Create it once:
```bash
cd backend
python -m scripts.create_admin --username admin --email you@example.com
```
Then open `/docs`, click **Authorize**, and log in with that username/password.

| Method | Path | Purpose |
|---|---|---|
| POST | /api/admin/login | form login -> JWT |
| GET | /api/admin/me | current admin |
| GET | /api/admin/reports | list (filter `status`, `type`, `q`, paging) |
| GET | /api/admin/reports/{id} | one report (full contact details) |
| POST | /api/admin/reports/{id}/approve | approve (found -> creates Item in custody) |
| POST | /api/admin/reports/{id}/reject | reject with reason |
| POST | /api/admin/reports/{id}/close | manually close a LOST report |
| GET | /api/admin/audit-logs | audit trail |

## Matching engine (Phase 4)
Keyword-based weighted score (0-100), no ML. Weights: item name 25, category 20, location 15,
color 10, brand 10, date 10, description 10. Pairs scoring >= `MATCH_THRESHOLD` (default 50) are
stored as SUGGESTED. Runs automatically whenever a report is approved.

| Method | Path | Purpose |
|---|---|---|
| GET | /api/admin/matches | list (filter `status`, `min_score`, paging), best score first |
| GET | /api/admin/matches/{id} | detail with per-field score breakdown |
| GET | /api/admin/reports/{id}/matches | matches of one report |
| POST | /api/admin/matches/{id}/confirm | confirm: lost -> MATCHED, item -> MATCHED, owner emailed |
| POST | /api/admin/matches/{id}/dismiss | dismiss with reason |
| POST | /api/admin/matches/rescan | re-run matching for all open lost reports |

## Claims & handover (Phase 5)
Flow: match confirmed -> owner claims (OTP to the email on the lost report) -> admin verifies proof ->
admin records handover -> item HANDED_OVER, both reports CLOSED.

**Schema changed in Phase 5** (otp_verifications got `claim_id`/`purpose`): delete your old
`lostfound.db` once, and restart. (Dev only; no migrations yet.)

| Method | Path | Purpose |
|---|---|---|
| POST | /api/claims | start claim `{tracking_code, claimant_name, proof_description, claimant_phone?}` |
| POST | /api/claims/{lost_code}/otp/verify · /otp/resend | claim OTP |
| GET | /api/claims/{lost_code} | public claim status |
| GET | /api/admin/claims · /{id} | review queue (filter `status`) |
| POST | /api/admin/claims/{id}/approve · /reject | verify proof |
| POST | /api/admin/claims/{id}/handover | record handover (stores only last 4 of ID) |
| GET | /api/admin/handovers | handover history |

## Unclaimed items & open for collection (Phase 6)
Flow: found item approved (IN_CUSTODY) -> after `UNCLAIMED_AFTER_DAYS` (30) flagged UNCLAIMED by a background
sweep (also `POST /api/admin/items/sweep-unclaimed`) -> admin opens it for collection -> ANY user can request it
(OTP to the email they give) -> admin approves -> handover. Unclaimed items can still be matched to late lost reports.

**Schema changed again** (items, handover_records, collection_requests, otp_verifications): delete the old
`lostfound.db` once and restart.

| Method | Path | Purpose |
|---|---|---|
| GET | /api/admin/dashboard | counts of everything waiting for the admin |
| GET | /api/admin/items | items, oldest first (`status`, `min_age_days`) |
| POST | /api/admin/items/sweep-unclaimed | flag old items now |
| POST | /api/admin/items/{id}/open-for-collection | `{reason}` UNCLAIMED -> OPEN_FOR_COLLECTION |
| GET | /api/collection/items · /{code} | PUBLIC list (brand/description/photo withheld) |
| POST | /api/collection/requests | request an item `{tracking_code, requester_name, requester_email, reason}` |
| POST | /api/collection/requests/{ref}/otp/verify · /otp/resend | OTP |
| GET | /api/collection/requests/{ref} | public request status |
| GET | /api/admin/collection-requests · /{id} | review queue |
| POST | /api/admin/collection-requests/{id}/approve · /reject · /handover | decide + hand over |

## Frontend (Phase 7: React + Vite + Tailwind)
```bash
cd frontend
npm install
cp .env.example .env      # leave VITE_API_BASE empty in development
npm run dev               # http://localhost:5173  (backend must run on :8000)
```
The Vite dev server proxies `/api` and `/uploads` to the backend, so there are no CORS problems.

Public pages: Home, Report lost / found (OTP for lost), Track, Claim (OTP), Collect (unclaimed items, OTP).
Admin (`/admin`): Dashboard, Reports, Matches, Claims, Items, Collection requests, Handovers, Audit log.
Create the admin first with `python -m scripts.create_admin` (see Admin section).

## Docker (Phase 8)
```bash
cp .env.example .env            # then set SECRET_KEY (command is inside the file)
docker compose up --build       # site on http://localhost:8080
docker compose exec backend python -m scripts.create_admin --username admin --email you@example.com
```
* `frontend` (nginx) serves the React build and proxies `/api` and `/uploads` to `backend`, so the browser
  sees one origin. The backend port is not published.
* Database and photos live in the `lf_data` volume and survive `docker compose down` (use `-v` to wipe).
* With `EMAIL_BACKEND=console`, OTP codes appear in `docker compose logs -f backend`.
* `APP_ENV=production` is set by compose: weak `SECRET_KEY` stops startup and `/docs` is hidden.
* More detail (layers, state machines, security table, limitations): `docs/ARCHITECTURE.md`.

## Roadmap
1. DB schema + skeleton  ✅
2. Report APIs + OTP (lost) + tracking  ✅
3. Admin auth + moderation + audit log  ✅
4. Matching engine  ✅
5. Claim (OTP), verification, handover  ✅
6. Unclaimed -> open for collection  ✅
7. React frontend (public + admin pages; not yet verified end-to-end)
8. Docker + final polish  ✅
