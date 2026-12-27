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
| Ops | Docker Compose · GitHub Actions (tests on PostgreSQL, browser E2E, pip-audit, npm audit, Trivy) |
| Tests | 480 backend tests on PostgreSQL (every BR-xx, an independent spec oracle on 300 random data packs, API, hostile input) · 9 Playwright browser tests · 3 frontend tests · 97% coverage |
| Security | 10 Docker Hub tools: gitleaks, semgrep, hadolint, Trivy (config, deps, images), Schemathesis API fuzzing, OWASP ZAP passive + active, k6 load ([report](docs/testing/security-testing.md)) |
| Docs | [`docs/`](docs/README.md): how-to guides (run, test, build, deploy, operate), architecture + UML, coding standards, test plan and report |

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
| `WEB_CONCURRENCY` | `4` | API worker processes (uvicorn), about one per CPU core |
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

**Only Docker is needed:** every test level runs in a container from a pinned image.
For a guided, step-by-step run see **[§ 10 Hands-on: test it on your laptop](#10-hands-on-test-it-on-your-laptop)**.

| Level | Command | What it proves |
|---|---|---|
| Backend unit, golden, spec oracle, API (on PostgreSQL 16) | `docker compose -f docker-compose.test.yml run --rm backend-tests` | Every BR-xx and §6 edge case; §8 summary; an independent oracle on 300 random dirty packs; every endpoint with hostile input |
| Frontend unit, type-check, build, `npm audit` | `docker compose -f docker-compose.test.yml run --rm frontend-tests` | Formatting helpers; the bundle compiles |
| Browser end-to-end (Playwright, Chromium) | `docker compose -f docker-compose.test.yml run --rm e2e` (stack must be up) | Every §7 screen and US-1..US-8 |
| Security, fuzzing, load | `.\scripts\security-scan.ps1` (macOS/Linux: `./scripts/security-scan.sh`) | Secrets, SAST, Dockerfile and IaC lint, CVEs, API fuzzing, OWASP ZAP passive and active scans, k6 load |

Details: [run the tests](docs/how-to/run-tests.md) · [security testing](docs/testing/security-testing.md) ·
[test strategy](docs/testing/test-strategy.md) · [latest test report](docs/testing/test-report.md).

**Without Docker** (Python 3.12 venv, see §3): `cd backend && pytest` runs the same backend suite
on a temporary SQLite file (one PostgreSQL-only concurrency test is skipped);
`./scripts/test-backend.sh` (Windows `.\scripts\test-backend.ps1`) runs it on a throw-away
PostgreSQL instead.

CI (`.github/workflows/ci.yml`) runs all of the above on every push.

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
| `GET` | `/api/dashboard` | Section 8 summary plus dollar totals for the dashboard (`total_allocated_usd`, `credit_price_usd`, `imported_at`) |
| `GET` | `/api/exports/register.csv` | Cleaned register as CSV |
| `GET` | `/api/health` | Liveness |

Errors are JSON `{"detail": "..."}`: 404 unknown agent or no import yet, 413 file too
large, 422 invalid input (e.g. a missing CSV column, a short Keep note, an unknown
`stage` or `sort` value). Every response carries an `X-Request-ID` header.

## 7. Architecture in a few lines

- **`backend/app/domain/`** holds every business rule as pure functions (no DB, no web).
  `pipeline.run_pipeline()` applies them in spec order and is shared by the API,
  the CLI and the tests. Rule ids (`BR-xx`) appear in comments and test names.
- **`backend/app/services/`** contains the use cases. An import runs the pipeline and replaces the
  register in **one transaction**, so a bad file changes nothing.
- **The database stores the computed register.** The section 8 summary is frozen on
  the import run, because decisions must not change it (BR-21).
- **The UI is presentation only.** It never recomputes a rule.
- **Imports are serialised** with a PostgreSQL advisory lock, so two uploads at once cannot interleave.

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
│   ├── tests/         # unit, golden, spec oracle, API
│   └── Dockerfile
├── frontend/              # React + Vite + TS, nginx Dockerfile
├── data/                  # supplied CSVs (source of truth)
├── results/summary.json   # required output
├── e2e/                   # Playwright browser tests
├── docs/                  # how-to guides, architecture + UML, standards, test plan/report
├── scripts/               # test-backend.sh / .ps1 (PostgreSQL in Docker)
├── docker-compose.yml     # one-command stack
├── docker-compose.prod.yml  # production override (docs/how-to/deploy.md)
├── docker-compose.test.yml  # throw-away test PostgreSQL
├── .github/workflows/ci.yml
├── PROGRESS.md            # build log / resume file
└── AI_USAGE.md
```

## 8. Assumptions

Where the spec left room, I chose the reading below. Each one is enforced by a test.
Items marked **(PO)** were confirmed with the product owner on 2026-12-26. The full list
with the questions asked is in [`docs/assumptions-and-decisions.md`](docs/assumptions-and-decisions.md).

**Import and cleaning**
1. `rows_in_file` counts data rows (header excluded), including duplicates and rejected rows.
2. **(PO)** A row whose `agent_id` is blank after trimming cannot be an agent. It is **rejected**: counted in `rows_in_file`, listed on the data quality page, and kept out of duplicates and the register.
3. CSV headers are matched after trimming and lower-casing. A UTF-8 BOM is tolerated, extra columns are ignored, blank lines are skipped. A missing required column rejects the whole import with 422 and nothing is changed.
4. `exported_at` is compared as a UTC instant, not as text. An unreadable value sorts as the oldest export instead of crashing.
5. **(PO)** Date-times with fractional seconds (`…:00.123Z`) are **accepted**; the fraction never changes the date. A date-time with a space instead of `T` is invalid.
6. The future-date check (BR-04) runs on the UTC date **after** conversion.
7. **(PO)** `UNKNOWN_CONNECTOR` is logged once per distinct unknown connector per agent, so `issue_counts` counts occurrences, not agents. The same applies to every issue code.
8. A connector catalog row with a tier other than Low/Medium/High is treated as High.
9. `environment` is stored as given (the spec says it is clean) and is not validated.

**Ownership and notices**
10. **(PO)** Employment status is matched case-insensitively. An unrecognised status is treated like an owner who is not in the directory (Unknown, `OWNER_NOT_FOUND`, not reachable).
11. For a terminated owner, the owner contact is the owner's manager, if reachable, and the manager contact is *that* person's manager, if reachable.
12. Only Notify, Warn, Disable and Retire send notices. Exempt, Active and Data issue agents send none, so `notifications_by_stage` counts only those four stages.

**Exemptions**
13. **(PO)** Checks run in this order: **expired first**, then unknown agent. An exemption for an unknown agent that is also expired counts only as `EXEMPTION_EXPIRED`. This is the product owner's choice. BR-14's wording ("Otherwise …") could be read the other way. A blank `agent_id` counts as an unknown agent.
14. **(PO)** `EXEMPTION_EXPIRED` is counted per exemption row, even when the same agent also has another valid exemption (for example AGT-0021).
15. `expires_on` uses the BR-03 formats. A future date is of course allowed (BR-04 applies only to agent fields).

**Review and decisions**
16. **(PO)** A decision can be recorded for any agent in the register, not only for agents in the queue. Reviewers may act from the agent detail page.
17. The Keep note is trimmed before the 10-character check, and a reviewer name is required.
18. **(PO)** Decisions are append-only: the latest one is current, and the history is shown on the agent page.
19. **(PO)** On re-import, decisions of agents still in the export are kept. Decisions of agents that left the export are deleted, following "as long as the agent is still in the export". The import response reports how many were kept or dropped.
20. **(PO)** There is no sign-in. The reviewer types their name, and the browser remembers it.

**Reporting**
21. `average_risk_score` covers every agent in the register, including Data issue agents.
22. A per-agent monthly cost is shown, rounded half up to 2 decimal places, like every money value.
23. Every import needs all four files, because the rules cross-reference them.
24. The search box treats `%` and `_` as literal characters.
25. **(PO)** Deployment target is Docker Compose on a single VM behind a TLS proxy ([`docs/how-to/deploy.md`](docs/how-to/deploy.md)). There is no built-in auth, so restrict access at the proxy.

## 9. Troubleshooting

| Symptom | Fix |
|---|---|
| `port is already allocated` | Set `WEB_PORT` / `API_PORT` in `.env` |
| UI says "No data imported yet" | Use the Import page, or run `docker compose exec api python -m app.cli import /data` |
| Start from scratch | `docker compose down -v && docker compose up --build` |
| Anything else | [`docs/how-to/operate.md`](docs/how-to/operate.md) |
| `ModuleNotFoundError: app` when running `alembic` | Run it from the `backend/` folder |

## 10. Hands-on: test it on your laptop

About 20 minutes. Every command runs in **Windows PowerShell** from the repo folder. On
macOS/Linux use the same commands with `/` instead of `\` and the `.sh` scripts.

### Step 0. What you need

| Tool | Why | Check |
|---|---|---|
| Docker Desktop, running, with **4 GB+ memory** (Settings, then Resources) | Runs the app, the database and every test tool | `docker version` shows a *Server* section |
| Git | To clone the repo | `git --version` |

Nothing else. Python, Node, Playwright, ZAP, Trivy and the rest come as Docker images. The
first run downloads about 3 GB of images; later runs are quick.

### Step 1. Get the code and start the app

```powershell
git clone <this-repo> fleetwatch
cd fleetwatch
docker compose up -d --build --wait     # ~2 min first time; ends when all 3 containers are healthy
docker compose ps                       # db, api, web: all "healthy"
```

Open **http://localhost:8080**. The supplied data was imported automatically.

### Step 2. Try it by hand (5 minutes)

| Do this | You should see |
|---|---|
| **Dashboard** | 300 agents, 33 orphaned, queue 188, credits 425,600 ($4,256.00), reclaimable $1,693.50 |
| **Register**: Stage = Retire | 58 agents. Then click the **Risk** header twice: highest first (100) |
| Search `agt-0092`, open it | Stage *Data issue*, issues `NO_USABLE_DATES` …, the score breakdown adds up to 15 |
| **Review queue**: Decide on the first row, enter your name, choose **Keep** with the note "short" | Refused: Keep needs a 10-character note |
| Same row, **Retire** | The row leaves the queue. The dashboard numbers do **not** change (BR-21) |
| **Data quality** | 311 rows read, 11 duplicates, issue counts, 13 exemptions with status |
| **Import**: upload the 4 files in `data\` again | "done". Your decision is still on the agent |
| http://localhost:8000/docs | Swagger UI: try any endpoint, e.g. `GET /api/agents?stage=Bogus` gives 422 |

The full manual checklist is in [docs/testing/manual-test-plan.md](docs/testing/manual-test-plan.md).

### Step 3. Run the automated tests

```powershell
docker compose -f docker-compose.test.yml run --rm backend-tests    # ~1 min: expect "480 passed", coverage 97%
docker compose -f docker-compose.test.yml run --rm frontend-tests   # expect "3 passed", "built", "0 vulnerabilities"
docker compose -f docker-compose.test.yml run --rm e2e              # expect "9 passed"; screenshots in docs\screenshots\
docker compose -f docker-compose.test.yml down                      # remove the test database
```

Run one backend file or test:
`docker compose -f docker-compose.test.yml run --rm -e PYTEST_ARGS="tests/test_api_edge.py -k nul" backend-tests`.

### Step 4. Run the security, fuzz and load tests

```powershell
.\scripts\security-scan.ps1            # all 10 tools, ~10 min. Or: -Mode static / -Mode dynamic
```

Each tool prints `PASS` or `FAIL`. Logs go to `reports\<tool>.log`, and the ZAP HTML reports to
`reports\zap\baseline.html` and `reports\zap\api-scan.html` (open them in a browser). Run a
single tool with `docker compose -f docker-compose.security.yml run --rm <tool>`.
The tools are listed in [docs/testing/security-testing.md](docs/testing/security-testing.md).

If PowerShell refuses to run scripts, allow them for this window only:
`Set-ExecutionPolicy -Scope Process Bypass`.

### Step 5. Reset when you are done

The browser tests and the scanners import files and record decisions. Return to a clean,
freshly imported register with:

```powershell
docker compose down -v; docker compose up -d --wait
```

Stop everything: `docker compose down -v`.

### If something goes wrong

| Problem | Fix |
|---|---|
| `port is already allocated` (8080, 8000 or 5433) | Stop what uses it, or set `WEB_PORT` / `API_PORT` in a `.env` file |
| `network fleetwatch_default not found` | Start the app first (Step 1): e2e and the dynamic scanners attach to it |
| e2e or k6 fail right after other tests | Reset the data (Step 5), then re-run. They expect the supplied data pack |
| A scanner is slow on its first run | It is downloading its image or vulnerability database. Later runs use the cache |
| `docker` errors such as "Internal Server Error" | Restart Docker Desktop and wait until it says *Running* |
