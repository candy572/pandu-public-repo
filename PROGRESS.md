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
- User constraints: no file > 500 lines (largest is ~240), keep it simple, keep docs and this file current.

## Phase status

| # | Phase | Status |
|---|-------|--------|
| 0 | Repo skeleton, progress file, data copied to `data/` | ✅ done |
| 1 | Domain rules engine + unit tests per BR | ✅ done |
| 2 | CLI + `results/summary.json` | ✅ done |
| 3 | Persistence: models, Alembic migration `0001`, import service | ✅ done |
| 4 | REST API + API tests (SQLite locally, PostgreSQL in CI) | ✅ done |
| 5 | Front end: dashboard, register, detail, queue, data quality, import | ✅ done |
| 6 | DevOps: Dockerfiles, compose, CI (tests, audits, image build, smoke test, Trivy) | ✅ done, ⚠ compose not run locally (see below) |
| 7 | Docs: README, `docs/architecture.md` (UML), `docs/business-rules.md`, `AI_USAGE.md` | ✅ done |

**Verified locally:** 131 backend tests pass (97% coverage), ruff clean, pip-audit and npm audit clean,
front end builds and its 3 tests pass. The real server (uvicorn + Alembic + SQLite + auto-import) was smoke-tested.

**Not verified locally:** `docker compose up --build`. The Docker Desktop engine on the dev machine
returned "Internal Server Error". `docker compose config` validates. The CI `images` job builds and smoke-tests the stack.

## Key results (supplied data, AS_OF 2026-12-15)

300 agents (311 rows, 11 duplicates) · stages A151/N10/W16/D57/R58/E7/DataIssue1 ·
bands L73/M130/H86/C11 · avg 38.97 · orphaned 33 · queue 188 · reclaimable 169,350 credits = $1,693.50.

## Where things are

| Need to… | Open |
|---|---|
| Change a business rule | `docs/business-rules.md` (rule → file → test), then `backend/app/domain/*.py` |
| Change an endpoint | `backend/app/api/routes.py`, `schemas.py`, `services/register_service.py` |
| Change the schema | Add a new file in `backend/alembic/versions/`, update `backend/app/db/models.py` |
| Change a screen | `frontend/src/pages/*.tsx`; API types are in `frontend/src/api.ts` |
| Regenerate the summary | `cd backend && python -m app.cli summary ../data --out ../results/summary.json` |

## Key decisions (do not re-litigate)

- The rules engine is pure functions over dataclasses; the DB stores the *computed* register.
- The summary is computed at import and frozen on `import_runs.summary` (BR-21: decisions never change it).
- `review_decisions` is append-only with no FK to agents. Re-import deletes the decisions of agents that left the export.
- Rows with a blank `agent_id` are rejected (they appear on the data quality page), not crashed on.
- Money and averages use `Decimal` with ROUND_HALF_UP.
- No UI component or chart library (CSS bar charts).
- The 23 spec ambiguities are documented in README §8 "Assumptions".

## Next actions (optional / nice to have)

1. Run `docker compose up --build` on a machine with a working Docker engine, then tick Phase 6.
2. Push to GitHub and confirm the CI workflow is green (first run on PostgreSQL).
3. Optional extras from spec §4: reviewer sign-in, Helm chart/K8s manifests, an audit history view.
4. Optional: screenshots or a short screen recording for the submission.
