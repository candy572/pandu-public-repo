# Fleetwatch – Project Progress (resume file)

> **Read this first in a new session.** It is the single source of truth for
> what is built, what is next, and the decisions already made. Do not re-read
> the whole repo; open only the files named in the phase you are working on.

## Context in 5 lines

- Take-home exercise: build **Fleetwatch**, an AI-agent register (spec: `BUILD_SPEC.md`).
- Input: 4 CSVs in `data/`. Output that is graded: `results/summary.json` (= `GET /api/summary`).
- Stack: Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 16 · React + Vite + TypeScript · Docker Compose · GitHub Actions.
- All business rules (BR-01..BR-24) live in **`backend/app/domain/`** – pure Python, no DB, no web.
- Hard constraints from the user: no file > 500 lines, keep it simple, keep docs + this file current.

## Phase plan and status

| # | Phase | Status |
|---|-------|--------|
| 0 | Repo skeleton, progress file, data copied to `data/` | ✅ done |
| 1 | Domain rules engine (`backend/app/domain/`) + unit tests per BR | ✅ done (118 tests) |
| 2 | CLI + `results/summary.json` generated from supplied data | ✅ done |
| 3 | Persistence: SQLAlchemy models + Alembic migration + import service | ✅ done |
| 4 | REST API (FastAPI) + API tests | ✅ done (131 tests, 97% cov) |
| 5 | Front end (React/Vite/TS): dashboard, register, detail, queue, data quality, import | ✅ done |
| 6 | DevOps: Dockerfiles, docker-compose, GitHub Actions CI | ⏳ next |
| 7 | Docs: README, architecture + UML (Mermaid), business-rule traceability, AI_USAGE | ⬜ |

## Key decisions (do not re-litigate)

- Rules engine is pure functions over dataclasses; DB stores the *computed* register.
- Summary JSON is computed at import time and stored on the import run (decisions never change it, BR-21).
- Decisions table is separate from agents; re-import replaces agents, keeps decisions of agents still in the export.
- Local tests run on SQLite (no Docker needed); CI runs the same tests on PostgreSQL.

## Next action

Start Phase 1 (see table). Update this file at the end of every phase.
