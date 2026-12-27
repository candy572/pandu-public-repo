# How to build Fleetwatch

← [Documentation hub](../README.md) · [Project README](../../README.md)

## Container images (what gets deployed)

```bash
docker compose build              # builds fleetwatch-api and fleetwatch-web
```

| Image | Dockerfile | Contents |
|---|---|---|
| `fleetwatch-api` | `backend/Dockerfile` | python:3.12-slim. Pinned dependencies, non-root user `app`, `HEALTHCHECK` on `/api/health`. The entrypoint runs `alembic upgrade head`, then uvicorn |
| `fleetwatch-web` | `frontend/Dockerfile` | Multi-stage: node:20 builds the bundle, then `nginx-unprivileged:1.29-alpine` (non-root, port 8080, `apk upgrade`, `HEALTHCHECK`) serves it and proxies `/api`. Security headers and CSP in `security-headers.conf`; SPA fallback |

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

## The CI pipeline (`.github/workflows/agent-fleet-ci.yml` at the repo root)

The project is the `Agent-Fleet/` folder of a larger repo, so the workflow lives at the repo root (the only place GitHub reads workflows), runs with `working-directory: Agent-Fleet`, and triggers only on changes under `Agent-Fleet/`.

Runs on every push and pull request:

1. **backend**: ruff, then pytest with coverage on a PostgreSQL 16 service. It then checks that `app.cli summary` equals the committed `results/summary.json`, and runs pip-audit.
2. **frontend**: `npm ci`, then vitest, then `npm run build`, then `npm audit`.
3. **security**: gitleaks (every file in `Agent-Fleet/`), semgrep, hadolint, trivy-config and trivy-fs from `docker-compose.security.yml`.
4. **images** (needs 1–3): `docker compose build`, then start the stack and check that the live `/api/summary` equals `results/summary.json`. Then it runs the Playwright browser tests, Schemathesis, OWASP ZAP (baseline and active API scan), k6 and a Trivy image scan that fails on fixable HIGH/CRITICAL CVEs. Screenshots and security reports are uploaded as artifacts.

Every GitHub Action is pinned to a commit SHA.

## Making a release

1. Make sure CI is green on `main`.
2. Update `PROGRESS.md` and note any behaviour change in the README's assumptions.
3. Tag the release: `git tag -a v1.0.0 -m "v1.0.0" && git push --tags`.
4. Build and push images tagged `v1.0.0` (above), then follow [deploy](deploy.md).
