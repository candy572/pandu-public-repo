# Fleetwatch – AI Agent Fleet Register

Fleetwatch imports the AI-agent platform export and the HR directory, cleans them
by fixed rules, scores every agent for risk, places it on the inactivity ladder,
builds a prioritised review queue and shows the state of the fleet on a dashboard.

The full brief is in [`BUILD_SPEC.md`](BUILD_SPEC.md). The required output for the
supplied data is in [`results/summary.json`](results/summary.json).

| | |
|---|---|
| Backend | Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 16 |
| Frontend | React 18 · TypeScript · Vite · React Router |
| Ops | Docker Compose · GitHub Actions (tests on PostgreSQL, pip-audit, npm audit, Trivy) |
| Tests | 131 backend tests (every BR-xx + API) · 3 frontend tests · 97% backend coverage |

---

## 1. Quick start (one command)

**Prerequisites:** Docker Desktop (or Docker Engine + Compose v2) and Git.

```bash
git clone <this-repo> fleetwatch
cd fleetwatch
docker compose up --build
```

Then open **http://localhost:8080**.

On first start the API applies the database migrations and imports `data/`
automatically, so the dashboard has data straight away. To start empty and
upload the files yourself, set `AUTO_IMPORT_DIR=` (empty) in `.env`.

| URL | What |
|---|---|
| http://localhost:8080 | Web UI |
| http://localhost:8000/docs | Interactive API docs (OpenAPI / Swagger) |
| http://localhost:8000/api/summary | Section 8 summary JSON |

Stop with `Ctrl+C`; `docker compose down -v` also deletes the database volume.

## 2. Configuration

Everything is configured with environment variables. **No configuration is
needed to run locally**; every value has a working default. To override,
copy `.env.example` to `.env` and edit it.

| Variable | Default | Meaning |
|---|---|---|
| `AS_OF_DATE` | `2026-12-15` | "Today" for every rule (the system clock is never used) |
| `CREDIT_PRICE_USD` | `0.01` | Price of one platform credit |
| `GOVERNANCE_MAILBOX` | `ai-governance@kestrelridge.example` | Fallback and Disable/Retire notice recipient |
| `DATABASE_URL` | `postgresql+psycopg://fleetwatch:fleetwatch@localhost:5432/fleetwatch` | SQLAlchemy URL (compose sets it to the `db` service) |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `fleetwatch` | Database created by compose. Change the password outside local use |
| `AUTO_IMPORT_DIR` | `/data` in compose, empty otherwise | Folder imported on start-up when the register is empty |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `CORS_ORIGINS` | `http://localhost:8080` | Comma-separated origins allowed to call the API directly |
| `MAX_UPLOAD_MB` | `10` | Size limit per uploaded CSV |
| `API_PORT` / `WEB_PORT` | `8000` / `8080` | Host ports |

## 3. Running without Docker (development)

Needs Python 3.12+ and Node 20+. PostgreSQL is optional: SQLite works for local
development and tests.

**Backend**

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt

# Use SQLite for a quick start (or point DATABASE_URL at your PostgreSQL)
export DATABASE_URL=sqlite:///./fleetwatch.db          # PowerShell: $env:DATABASE_URL="sqlite:///./fleetwatch.db"
alembic upgrade head                                    # create the schema
python -m app.cli import ../data                        # load the supplied data
uvicorn app.main:app --reload                           # http://localhost:8000/docs
```

**Frontend** (in a second terminal)

```bash
cd frontend
npm ci
npm run dev                                             # http://localhost:5173, proxies /api to :8000
```

## 4. Tests and quality checks

```bash
cd backend
pytest                                  # all tests (SQLite, no services needed)
pytest --cov                            # with coverage
ruff check app tests alembic            # lint
pip-audit -r requirements.txt           # known vulnerabilities

cd ../frontend
npm test                                # vitest
npm run build                           # type-check + production build
```

To run the API tests against PostgreSQL (as CI does), set
`TEST_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/dbname`. That database is reset.

**What the tests cover**

- `test_cleaning.py`: BR-01, BR-03 to BR-09, including every invalid example in the spec.
- `test_dedupe_and_ladder.py`: BR-02 (later row does *not* always win), BR-11 to BR-14, every stage boundary.
- `test_people_scoring.py`: BR-10, BR-15 to BR-20, including the spec's worked example (55, High) and notice routing for terminated owners.
- `test_pipeline_golden.py`: runs the whole engine on `data/` and asserts it equals `results/summary.json`.
- `test_api.py`: every endpoint through real Alembic migrations; decisions, re-import and the malformed-file path.

CI (`.github/workflows/ci.yml`) runs all of this on every push, on PostgreSQL,
then builds both images, starts the stack and checks that the live
`/api/summary` equals `results/summary.json`.

## 5. Regenerating `results/summary.json`

```bash
cd backend
python -m app.cli summary ../data --out ../results/summary.json
```

This uses the same `run_pipeline()` as the API, with no database. The golden test and
a CI step fail if the committed file is out of date.

## 6. API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/imports` | Multipart upload of `agents`, `employees`, `connectors`, `exemptions`. Returns counts. Replaces the register, keeps decisions (BR-21) |
| `GET` | `/api/imports/latest` | Data quality: rows read, duplicates, rejected rows, issue counts, exemption problems |
| `GET` | `/api/agents` | Register. Filters `stage`, `risk_band`, `owner_status`, `environment`, `in_queue`; `q` free text; `sort` (`-risk_score` = descending); `page`, `page_size` |
| `GET` | `/api/agents/{agent_id}` | One agent with score breakdown, issues, notice recipients, exemptions, decision history |
| `GET` | `/api/review-queue` | Open queue in BR-20 order; `include_decided=true` shows all |
| `POST` | `/api/agents/{agent_id}/decision` | `{"decision": "Keep"\|"Disable"\|"Retire", "reviewer": "...", "note": "..."}` |
| `GET` | `/api/summary` | Section 8 JSON, exactly |
| `GET` | `/api/exports/register.csv` | Cleaned register as CSV |
| `GET` | `/api/health` | Liveness |

Errors are JSON `{"detail": "..."}`: 404 unknown agent or no import yet, 413 file too
large, 422 invalid input (e.g. a missing CSV column, a short Keep note).

## 7. Architecture in a few lines

- **`backend/app/domain/`** holds every business rule as pure functions (no DB, no web).
  `pipeline.run_pipeline()` applies them in spec order and is shared by the API,
  the CLI and the tests. Rule ids (`BR-xx`) appear in comments and test names.
- **`backend/app/services/`** contains the use cases. An import runs the pipeline and replaces the
  register in **one transaction**, so a bad file changes nothing.
- **The database stores the computed register.** The section 8 summary is frozen on
  the import run, because decisions must not change it (BR-21).
- **The UI is presentation only.** It never recomputes a rule.

Details, UML (component, class, sequence, state, activity, ER) and design decisions:
[`docs/architecture.md`](docs/architecture.md). Rule-to-code-to-test map:
[`docs/business-rules.md`](docs/business-rules.md).

```
.
├── backend/
│   ├── app/
│   │   ├── domain/        # BR-01..BR-24: cleaning, dedupe, people, ladder, scoring, summary, pipeline
│   │   ├── services/      # import_service (atomic replace), register_service (queries, decisions, CSV)
│   │   ├── db/            # SQLAlchemy models, session
│   │   ├── api/           # routes, Pydantic schemas
│   │   ├── config.py      # env-var settings
│   │   ├── logging_config.py
│   │   ├── main.py        # FastAPI app, middleware, error handling
│   │   └── cli.py         # `summary` and `import` commands
│   ├── alembic/           # migrations
│   ├── tests/
│   └── Dockerfile
├── frontend/              # React + Vite + TS, nginx Dockerfile
├── data/                  # supplied CSVs (source of truth)
├── results/summary.json   # required output
├── docs/                  # architecture + UML, business-rule traceability
├── docker-compose.yml
├── .github/workflows/ci.yml
├── PROGRESS.md            # build log / resume file
└── AI_USAGE.md
```

## 8. Assumptions

Where the spec left room, I chose the reading below. Each one is enforced by a test.

**Import and cleaning**
1. `rows_in_file` counts data rows (header excluded), including duplicates and rejected rows.
2. A row whose `agent_id` is blank after trimming cannot be an agent. It is **rejected**: counted in `rows_in_file`, listed on the data quality page, and kept out of duplicates and the register. The spec does not cover this case; it is a judgement call.
3. CSV headers are matched after trimming and lower-casing. A UTF-8 BOM is tolerated, extra columns are ignored, blank lines are skipped. A missing required column rejects the whole import with 422 and nothing is changed.
4. `exported_at` is compared as a UTC instant, not as text. An unreadable value sorts as the oldest export instead of crashing.
5. Date-times with fractional seconds (`…:00.123Z`) are invalid, because the spec lists only `HH:MM` and `HH:MM:SS`. A date-time with a space instead of `T` is invalid too.
6. The future-date check (BR-04) runs on the UTC date **after** conversion.
7. `UNKNOWN_CONNECTOR` is logged once per distinct unknown connector per agent, so `issue_counts` counts occurrences, not agents. The same applies to every issue code.
8. A connector catalog row with a tier other than Low/Medium/High is treated as High.
9. `environment` is stored as given (the spec says it is clean) and is not validated.

**Ownership and notices**
10. Employment status is matched case-insensitively. An unrecognised status is treated like an owner who is not in the directory (Unknown, `OWNER_NOT_FOUND`, not reachable).
11. For a terminated owner, the owner contact is the owner's manager, if reachable, and the manager contact is *that* person's manager, if reachable.
12. Only Notify, Warn, Disable and Retire send notices. Exempt, Active and Data issue agents send none, so `notifications_by_stage` counts only those four stages.

**Exemptions**
13. Checks run in this order: unknown agent first, then expired. An exemption for an unknown agent that is also expired counts only as `EXEMPTION_UNKNOWN_AGENT`. A blank `agent_id` counts as an unknown agent.
14. `EXEMPTION_EXPIRED` is counted per exemption row, even when the same agent also has another valid exemption (for example AGT-0021).
15. `expires_on` uses the BR-03 formats. A future date is of course allowed (BR-04 applies only to agent fields).

**Review and decisions**
16. A decision can be recorded for any agent in the register, not only for agents in the queue. Reviewers may act from the agent detail page.
17. The Keep note is trimmed before the 10-character check, and a reviewer name is required.
18. Decisions are append-only: the latest one is current, and the history is shown on the agent page.
19. On re-import, decisions of agents still in the export are kept. Decisions of agents that left the export are deleted, following "as long as the agent is still in the export". The import response reports how many were kept or dropped.
20. There is no sign-in. The reviewer types their name, and the browser remembers it.

**Reporting**
21. `average_risk_score` covers every agent in the register, including Data issue agents.
22. A per-agent monthly cost is shown, rounded half up to 2 decimal places, like every money value.
23. Every import needs all four files, because the rules cross-reference them.

## 9. Troubleshooting

| Symptom | Fix |
|---|---|
| `port is already allocated` | Set `WEB_PORT` / `API_PORT` in `.env` |
| UI says "No data imported yet" | Use the Import page, or run `docker compose exec api python -m app.cli import /data` |
| Start from scratch | `docker compose down -v && docker compose up --build` |
| `ModuleNotFoundError: app` when running `alembic` | Run it from the `backend/` folder |
