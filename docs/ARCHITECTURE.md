# Smart Lost & Found: architecture notes

## Layers (backend)
```
React SPA  --HTTP/JSON-->  routers/      thin HTTP layer: parse input, call a service, shape output
                           services/     business rules, state transitions, matching, OTP, email queue
                           models.py     SQLAlchemy 2.0 ORM, 11 tables
                           SQLite        one file, foreign keys ON
```
* Routers never contain business rules; services never touch HTTP. Domain problems are raised as `AppError`
  and turned into JSON by one handler.
* Every state-changing admin action writes an `audit_logs` row **in the same transaction** as the change.

## State machines
| Entity | States |
|---|---|
| Report | PENDING_OTP -> PENDING_REVIEW -> APPROVED -> MATCHED -> CLOSED (or REJECTED) |
| Item | IN_CUSTODY -> UNCLAIMED -> OPEN_FOR_COLLECTION -> HANDED_OVER; IN_CUSTODY/UNCLAIMED -> MATCHED -> HANDED_OVER |
| Match | SUGGESTED -> CONFIRMED / DISMISSED |
| Claim | PENDING_OTP -> PENDING -> APPROVED / REJECTED (or CANCELLED when superseded) |
| Collection request | PENDING_OTP -> PENDING -> APPROVED -> COLLECTED / REJECTED (or CANCELLED) |

## Security controls
| Threat | Control |
|---|---|
| Stolen password database | PBKDF2-HMAC-SHA256, per-user salt, iteration count stored with the hash |
| Brute-force login | 5 failures / 15 min lockout per username; dummy hash check hides which usernames exist |
| Token forgery / replay | HS256 JWT with `exp`; `sub` re-checked against the database on every request |
| OTP theft from the database | only an HMAC of the code is stored, bound to the report/claim/request id |
| OTP guessing | 6 digits, 10 min expiry, 5 attempts, resend invalidates older codes, per-report and per-email limits |
| Someone claims another person's item | claim OTP goes to the email registered on the lost report; admin compares proof |
| Malicious upload | real file signature checked (JPG/PNG/WEBP), size limit, random server-side file name |
| Enumeration of item states | public endpoints answer 404 for every non-open item |
| Contact data leaks | public tracking masks the email and never returns phone numbers |
| ID-number exposure | handover stores only the last 4 characters of an ID |
| Admin routes added without auth | test walks the route table and expects 401 on every `/api/admin/*` route |
| Weak production config | `APP_ENV=production` refuses to start with a short SECRET_KEY and hides `/docs` |

## Testing
`pytest` runs 78 test functions (79 cases) against an in-memory SQLite database: unit tests (matching score, hashing, tokens),
API tests per workflow, and end-to-end tests that walk a case from first report to closed case.
Email is replaced by a fake mailer, so tests read OTP codes from it.

## Known limitations (good material for the report's "future work")
* No database migrations (Alembic); schema changes mean recreating the SQLite file.
* The login limiter and the unclaimed sweeper live in process memory, so the API runs with one worker.
  A multi-instance deployment would need Redis (limiter) and a job queue / scheduler.
* SQLite allows one writer at a time; PostgreSQL would be the next step for real load.
* The admin JWT is kept in `sessionStorage` (readable by injected scripts); an httpOnly cookie plus CSRF
  protection would be stronger.
* Matching is keyword-based. It uses a synonym list and set similarity, not machine learning.
* No Content-Security-Policy header yet; nginx only sets nosniff, frame and referrer headers.
* Email is sent from a background task without retries.
