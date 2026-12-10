# Demo walkthrough (about 10 minutes)

## Start
```bash
cp .env.example .env
#   SECRET_KEY=<python -c "import secrets; print(secrets.token_urlsafe(48))">
#   UNCLAIMED_AFTER_DAYS=0        # demo only, so step 5 does not need 30 days. Put 30 back afterwards.
docker compose up --build        # site: http://localhost:8080
docker compose exec backend python -m scripts.create_admin --username admin --email you@example.com
docker compose logs -f backend   # keep this open in a second terminal: OTP codes appear here
```
With `EMAIL_BACKEND=console` every "email" (OTP, approvals) is printed in that log. Use `smtp` for real Gmail.

## Flow 1: owner gets the item back
1. **Report found**: item "Black leather wallet", category Wallets & Purses, colour Black, a location and today's date.
2. **Report lost**: a similar wallet (same category and place). Copy the tracking code (LF-...). Read the OTP from the log and verify it.
3. **Admin** (`/admin`, sign in): **Reports** → approve the found report, then the lost report.
   Approving creates the item in custody and runs matching automatically.
4. **Matches**: a suggestion appears with a score and a per-field breakdown. Confirm it.
   The lost report becomes MATCHED and the owner is emailed.
5. **Claim** (public): enter the lost tracking code, describe details only the owner knows, verify the OTP
   (it goes to the email on the lost report).
6. **Admin → Claims**: compare the proof with the report, approve, then record the **handover**
   (ID type and last 4 characters only). Both reports become CLOSED.

## Flow 2: nobody claims the item
5. Report another found item and approve it in **Admin → Reports**.
6. **Admin → Items**: click *Flag old items now* (works immediately because `UNCLAIMED_AFTER_DAYS=0`).
   The item shows as UNCLAIMED. Open it for collection and give a reason.
7. **Collect** (public): the item is listed without brand, description or photo. Open it, submit a request,
   verify the OTP from the log.
8. **Admin → Collection requests**: approve and record the handover.

## Finish with
* **Dashboard**: counts of everything waiting for the admin.
* **Audit log**: every admin action in order, written in the same transaction as the change.
* **Handovers**: the two completed cases, one from a claim and one from a collection.

## Talking points
Layers, state machines, the security table and the known limitations are in `docs/ARCHITECTURE.md`.

## If something goes wrong
| Symptom | Check |
|---|---|
| `docker compose up` stops with "Set SECRET_KEY" | `.env` is missing or `SECRET_KEY` is empty |
| Backend exits at start | `docker compose logs backend`: a SECRET_KEY under 32 characters is refused in production mode |
| "Cannot reach the server" in the browser | `docker compose ps`: backend should be *healthy* |
| No OTP shows up | `EMAIL_BACKEND` must be `console`, and you must be watching `docker compose logs -f backend` |
| Start over from scratch | `docker compose down -v` (deletes the database and photos) |
