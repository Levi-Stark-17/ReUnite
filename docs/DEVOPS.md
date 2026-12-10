# DevOps in this project

| Practice | Tool | Where |
|---|---|---|
| Version control | Git + GitHub | repository |
| Containerization | Docker (multi-stage frontend, non-root backend) | `backend/Dockerfile`, `frontend/Dockerfile` |
| Orchestration (local/prod) | Docker Compose, healthcheck, volume | `docker-compose.yml` |
| Reverse proxy | Nginx | `frontend/nginx.conf` |
| Config / secrets | `.env` files, GitHub Secrets | `.env.example` |
| Continuous Integration | GitHub Actions | `.github/workflows/ci.yml` |
| Continuous Delivery | GitHub Actions -> GHCR (ghcr.io) | `.github/workflows/cd.yml` |
| Automated testing | pytest (78 tests) | `backend/tests` |
| Monitoring (basic) | `/api/health` + Docker healthcheck | `backend/app/main.py` |

## Pipeline flow
```
git push -> [backend-test] + [frontend-build] -> [docker-build + smoke test] -> (main only) CD: push images to ghcr.io
```

## Commands
```bash
docker compose up --build          # run whole stack on http://localhost:8080
docker compose ps                  # backend should be "healthy"
docker compose logs -f backend     # see logs / OTP codes
```
