# How to build Fleetwatch

## Container images (what gets deployed)

```bash
docker compose build              # builds fleetwatch-api and fleetwatch-web
```

| Image | Dockerfile | Contents |
|---|---|---|
| `fleetwatch-api` | `backend/Dockerfile` | python:3.12-slim. Pinned dependencies, non-root user `app`, `HEALTHCHECK` on `/api/health`. The entrypoint runs `alembic upgrade head`, then uvicorn |
| `fleetwatch-web` | `frontend/Dockerfile` | Multi-stage: node:20 builds the bundle, then nginx:1.27-alpine serves it and proxies `/api` to the API. Includes security headers and an SPA fallback |

To tag images for a registry:

```bash
docker build -t registry.example.com/fleetwatch-api:1.0.0 backend
docker build -t registry.example.com/fleetwatch-web:1.0.0 frontend
docker push registry.example.com/fleetwatch-api:1.0.0
docker push registry.example.com/fleetwatch-web:1.0.0
```

## Frontend bundle only

```bash
cd frontend && npm ci && npm run build     # output: frontend/dist/
```

`npm run build` runs `tsc --noEmit` first, so a type error fails the build.

## Backend

Python is not compiled. The "build" is installing the pinned dependencies:

```bash
cd backend && pip install -r requirements.txt        # runtime only
cd backend && pip install -r requirements-dev.txt    # + test / lint tools
```

## The CI pipeline (`.github/workflows/ci.yml`)

Runs on every push and pull request:

1. **backend**: ruff, then pytest with coverage on a PostgreSQL 16 service. It then checks that `app.cli summary` equals the committed `results/summary.json`, and runs pip-audit.
2. **frontend**: `npm ci`, then vitest, then `npm run build`, then `npm audit`.
3. **images** (needs 1 and 2): `docker compose build`, then start the stack and check that the live `/api/summary` equals `results/summary.json`. Then it runs the Playwright browser tests, uploads screenshots as an artifact, and runs a Trivy image scan (report only).

## Making a release

1. Make sure CI is green on `main`.
2. Update `PROGRESS.md` and note any behaviour change in the README's assumptions.
3. Tag the release: `git tag -a v1.0.0 -m "v1.0.0" && git push --tags`.
4. Build and push images tagged `v1.0.0` (above), then follow [deploy](deploy.md).
