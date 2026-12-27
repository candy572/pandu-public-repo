# How to run the tests

← [Documentation hub](../README.md) · [Project README](../../README.md)

| Suite | Where | Needs | Count |
|---|---|---|---|
| Backend unit + golden + oracle + API | `backend/tests/` | Docker (or Python 3.12) | 480 |
| Frontend unit | `frontend/src/*.test.ts` | Node 20 | 3 |
| Browser end-to-end | `e2e/` | A running stack + Playwright | 9 |
| Lint / types / audits | — | Same tools | — |
| Security, fuzz, load (10 tools) | `docker-compose.security.yml` | Docker | — |

See [test strategy](../testing/test-strategy.md) for what each level proves.

## 0. Docker only (no Python or Node needed)

```bash
docker compose -f docker-compose.test.yml run --rm backend-tests     # ruff + pytest --cov on PostgreSQL 16
docker compose -f docker-compose.test.yml run --rm frontend-tests    # vitest + tsc + build + npm audit
docker compose up -d --build --wait                                   # the app, for the next two
docker compose -f docker-compose.test.yml run --rm e2e               # Playwright (Chromium) on every screen
./scripts/security-scan.sh                                            # Windows: .\scripts\security-scan.ps1
docker compose -f docker-compose.test.yml down                       # remove the test database
```

Pass pytest arguments with `-e PYTEST_ARGS="-k BR14"`. Security tools are described in
[security testing](../testing/security-testing.md).

The sections below run the same suites from a local Python/Node setup.

## 1. Backend on PostgreSQL (the default, same as CI)

The script starts a throw-away PostgreSQL 16 on port **5433**. The data lives in tmpfs, so nothing persists. The script then runs the whole suite with coverage and removes the container.

```bash
# from the repo root, after setting up backend/.venv (see run-locally.md)
./scripts/test-backend.sh                 # macOS / Linux / Git Bash
.\scripts\test-backend.ps1                # Windows PowerShell
./scripts/test-backend.sh -k decision     # extra args go to pytest
```

To run against your own PostgreSQL:

```bash
export TEST_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/empty_test_db
cd backend && pytest --cov
```

⚠ The API tests **drop and recreate** every table in that database. Never point `TEST_DATABASE_URL` at real data.

## 2. Backend without Docker (SQLite fallback)

```bash
cd backend && pytest
```

When `TEST_DATABASE_URL` is unset, the API tests use a temporary SQLite file. One PostgreSQL-only test, for concurrent imports, is skipped.

## 3. Useful subsets

```bash
pytest tests/test_pipeline_golden.py      # the whole BUILD_SPEC §8 summary, value by value
pytest tests/test_spec_oracle.py          # engine vs. independent oracle, real data + 300 random packs
pytest tests/test_api_edge.py             # hostile API input
pytest -k BR14                            # all tests for one business rule
```

## 4. Frontend

```bash
cd frontend
npm ci
npm test                 # vitest
npm run build            # type-check (tsc) + production bundle
```

## 5. Browser end-to-end (Playwright)

These tests drive Chromium through every screen of BUILD_SPEC §7 against a live stack. They also save screenshots to `docs/screenshots/`.

```bash
docker compose up -d --build --wait
pip install -r e2e/requirements.txt
python -m playwright install chromium
pytest e2e -p no:cacheprovider            # BASE_URL defaults to http://localhost:8080
```

The tests record reviewer decisions, so run them on a disposable stack, not on production data. Reset with `docker compose down -v`.

## 6. Lint, types and security audits (all run in CI)

```bash
cd backend && ruff check app tests alembic && pip-audit -r requirements.txt
cd frontend && npm audit --omit=dev
```

## 7. Mutation check (optional, manual)

This checks that the oracle tests actually catch bugs. Plant a bug in a rule, for example change `>=` to `>` in a `ladder.py` threshold, then run `pytest tests/test_spec_oracle.py`. It must fail. The latest results are in the [test report](../testing/test-report.md#mutation-check).
