# Fleetwatch – Project Progress (resume file)

> **Read this first in a new session.** It is the single source of truth for
> what is built, what is next, and the decisions already made. Do not re-read
> the whole repo; open only the files named for the task you pick up.

_Last updated: 2026-12-26_

## Context in 5 lines

- Take-home exercise: build **Fleetwatch**, an AI-agent register (spec: `BUILD_SPEC.md`).
- Input: 4 CSVs in `data/`. Graded output: `results/summary.json` (= `GET /api/summary`).
- Stack: Python 3.12 · FastAPI · SQLAlchemy 2.1 · Alembic · PostgreSQL 16 · React 18 + Vite + TS · Docker Compose · GitHub Actions.
- All business rules (BR-01..BR-24) live in **`backend/app/domain/`**: pure Python, no DB, no web.
- User constraints: no file > 500 lines (largest is ~250), keep it simple, keep docs and this file current.

## Phase status

| # | Phase | Status |
|---|-------|--------|
| 0 | Repo skeleton, progress file, data copied to `data/` | ✅ done |
| 1 | Domain rules engine + unit tests per BR | ✅ done |
| 2 | CLI + `results/summary.json` | ✅ done |
| 3 | Persistence: models, Alembic migration `0001`, import service | ✅ done |
| 4 | REST API + API tests | ✅ done |
| 5 | Front end: dashboard, register, detail, queue, data quality, import | ✅ done |
| 6 | DevOps: Dockerfiles, compose (+ prod and test overrides), CI | ✅ done, verified with `docker compose up` locally and from a clean clone |
| 7 | Docs: README, architecture (UML), business rules, AI usage | ✅ done |
| 8 | PO questions answered and applied (12 decisions) | ✅ done: `docs/assumptions-and-decisions.md` |
| 9 | Testing round: spec oracle, hostile API, Playwright E2E, mutation check, live acceptance | ✅ done: `docs/testing/test-report.md` (8 defects F1–F8 found and fixed) |
| 10 | How-to guides in `docs/how-to/` (run, configure, test, build, deploy, import, change a rule, operate) + coding standards | ✅ done |
| 12 | Reviewer-first README (banner, differentiators, Mermaid diagrams, screenshot gallery), docs hub with reading paths, back-links on every doc | ✅ done |
| 11 | Security round: 10 Docker Hub tools (`docker-compose.security.yml`, `scripts/security-scan.*`), Docker-only test runners (`docker-compose.test.yml`), README §10 hands-on guide | ✅ done: `docs/testing/security-testing.md` (S1–S10 found and fixed) |

**Verified locally (2026-12-26):**
- 480 backend tests pass on PostgreSQL 16 (in a container and via `scripts/test-backend.ps1`), with 97% coverage. On SQLite: 479 pass, 1 skipped.
- `security-scan.ps1`: all 10 tools PASS (gitleaks, semgrep, hadolint, trivy config/fs/images, schemathesis 1,179 cases, ZAP baseline + active 0 FAIL, k6 read p95 421 ms with 0 errors).
- 9 Playwright tests pass against the live stack; 3 frontend unit tests pass.
- 23/23 black-box acceptance checks pass. 5/5 fresh random packs match the oracle through the live stack.
- ruff, tsc, pip-audit and npm audit are all clean.

**Not yet verified:** CI on GitHub (nothing has been pushed).

## Key results (supplied data, AS_OF 2026-12-15)

300 agents (311 rows, 11 duplicates) · stages A151/N10/W16/D57/R58/E7/DataIssue1 ·
bands L73/M130/H86/C11 · avg 38.97 · orphaned 33 · queue 188 · total 425,600 credits ($4,256.00) ·
reclaimable 169,350 credits = $1,693.50.

## Where things are

| Need to… | Open |
|---|---|
| Change a business rule | `docs/how-to/change-a-business-rule.md`, then `backend/app/domain/*.py` **and** `backend/tests/spec_oracle.py` |
| Change an endpoint | `backend/app/api/routes.py`, `schemas.py`, `services/register_service.py` |
| Change the schema | Add a new file in `backend/alembic/versions/`, update `backend/app/db/models.py` |
| Change a screen | `frontend/src/pages/*.tsx`; API types are in `frontend/src/api.ts`; E2E in `e2e/test_ui.py` |
| Run tests | `docs/how-to/run-tests.md` (`scripts/test-backend.*` for PostgreSQL) |
| Deploy | `docs/how-to/deploy.md` + `docker-compose.prod.yml` |
| Regenerate the summary | `cd backend && python -m app.cli summary ../data --out ../results/summary.json` |

## Key decisions (do not re-litigate)

- The rules engine is pure functions over dataclasses; the DB stores the *computed* register.
- The summary is computed at import and frozen on `import_runs.summary` (BR-21).
- `review_decisions` is append-only with no FK to agents. Re-import deletes the decisions of agents that left the export (PO D5).
- Exemption check order: **expired before unknown agent** (PO D2). Fractional seconds are **accepted** (PO D11).
- Import endpoint is **sync** and takes a PostgreSQL advisory lock. Don't make it `async` (deadlock F7).
- API runs 4 uvicorn workers (`WEB_CONCURRENCY`). Auto-import locks before checking for data, so only one worker imports.
- Web image is `nginx-unprivileged` (port **8080** inside the container); security headers live in `frontend/security-headers.conf`. COOP and HSTS belong at the TLS proxy.
- No NUL characters reach PostgreSQL: rejected at the API (422), dropped from CSV.
- `/api/summary` is exactly §8; dashboard extras come from `/api/dashboard`.
- Money and averages use `Decimal` with ROUND_HALF_UP. No UI component or chart library.
- All PO decisions: `docs/assumptions-and-decisions.md`.

## Next actions

1. Push to GitHub and confirm CI is green (backend on PG, frontend, images + E2E + Trivy). **Only when the user asks.**
2. Optional extras from spec §4: reviewer sign-in, Helm chart/K8s manifests.
3. Optional: a short screen recording (screenshots already in `docs/screenshots/`).
