# Test report

← [Documentation hub](../README.md) · [Project README](../../README.md)

**Date:** 2026-12-26 · **Build:** `main` · **Environment:** Windows 11, Docker Compose v5.7, PostgreSQL 16-alpine, Chromium 131 (headless), 4 API workers

## Result: PASS ✅

| Suite | Result |
|---|---|
| Backend: unit, golden, oracle (real data + 300 random packs), API, hostile API, on **PostgreSQL 16** (in a container and via `scripts/test-backend.ps1`) | **480 passed**, 0 failed · coverage **97%** |
| Backend on SQLite fallback | 479 passed, 1 skipped (PostgreSQL-only concurrency test) |
| **Security, fuzz and load** (10 Docker Hub tools: gitleaks, semgrep, hadolint, Trivy ×3, Schemathesis, ZAP baseline + active, k6) | all PASS. See [security testing](security-testing.md) |
| Frontend unit (vitest) + type-check + production build | 3 passed · build OK |
| Browser E2E (Playwright, every §7 screen, live stack) | **9 passed**, 0 console errors |
| Black-box acceptance run against the live stack (curl through nginx) | **23 / 23 passed** |
| `results/summary.json` vs. CLI and vs. live `/api/summary` | identical, key order as in §8 |
| **Clean clone** (`git clone` into an empty folder, then `docker compose up --build --wait`, no `.env`) | 3 containers healthy; live summary identical |
| **Fresh data packs through the live stack** (5 random dirty packs → CSV → `POST /api/imports` → PostgreSQL → `/api/summary`, vs. the oracle) | **5 / 5 match** |
| ruff · `tsc` | clean |
| pip-audit · npm audit | 0 known vulnerabilities |

## Requirement coverage (BUILD_SPEC.md)

| Spec item | Verified by | Status |
|---|---|---|
| §4.1 Import, re-import keeps decisions | `test_api.py`, `test_api_edge.py`, E2E import, acceptance | ✅ |
| §4.2 PostgreSQL with migrations | Alembic `0001`; tests run the migrations on PG; `alembic_version` checked in the live DB | ✅ |
| §4.3 All 7 endpoints (+ `/api/dashboard`, `/api/imports/latest`) | API tests | ✅ |
| §4.4 Web UI: 5 screens | E2E, screenshots in `docs/screenshots/` | ✅ |
| §4.5 Tests for the rules and edge cases | One test class per BR; boundaries parametrised; oracle | ✅ |
| §4.6 One command | `docker compose up --build`: 3 healthy containers, data auto-imported | ✅ |
| §4.7 CI | `.github/workflows/agent-fleet-ci.yml` (repo root) (backend on PG, frontend, images + E2E + Trivy) | ✅ (not run on GitHub yet: nothing pushed) |
| §4.8 `results/summary.json` | CI diff step, golden test, live comparison | ✅ |
| BR-01..BR-24 | See [business-rules.md](../business-rules.md) | ✅ |
| §7 Screens, every listed element | E2E + manual | ✅ |
| §8 Summary exact | Golden + oracle + live | ✅ |
| §9 NFRs | Import 0.09–0.18 s; bad rows logged, never crash; env config; pinned deps; non-root image | ✅ |
| §10 Fresh data pack | Oracle agrees on 300 random packs; nothing hard-coded | ✅ |
| Nice to have: scanning, charts, reviewer identity, audit history | pip-audit, npm audit, Trivy; bar charts; typed reviewer name; decision history | ✅ (no K8s or sign-in, by choice) |

## Defects found by this test round (all fixed, each with a regression test)

| ID | Severity | Found by | Defect | Fix |
|---|---|---|---|---|
| F1 | Medium | Spec review §7 | The dashboard showed reclaimable dollars but not **total** dollars | Added `GET /api/dashboard`; `/api/summary` stays exactly §8 |
| F2 | Low | Spec review | Recipients were shown comma-separated | Joined with `;` in the UI and the CSV |
| F3 | Medium | Hostile API test | An invalid `sort` value silently fell back to id order | Now 422 |
| F4 | High | Hostile API test | An invalid enum filter (`?stage=Bogus`) silently returned 0 rows, which looks like "no agents" | Enum-typed query params, now 422 |
| F5 | High | Code review | Two simultaneous imports on PostgreSQL could interleave delete and insert | Transaction-scoped advisory lock |
| F6 | Medium | Hostile API test | Search `%` matched **every** agent (LIKE wildcards not escaped) | Escaped `%`, `_`, `\` |
| F7 | High | Concurrency test on PG | Concurrent uploads **deadlocked the server**: the async endpoint blocked the event loop while waiting for the lock | Import endpoint made sync (runs in the thread pool) |
| F8 | Low | Browser test | Sortable headers were clickable `<th>` cells: not keyboard-reachable, invisible to screen readers | Real `<button>`s with `aria-sort` |

## Defects found by the security round (S1–S10)

The security round found 10 more issues, all fixed, including **2 server crashes (500)** from API fuzzing, a log-forging header, a root nginx with 80 fixable CVEs, and mutable CI action tags. Full table: [security testing → findings](security-testing.md#findings-and-fixes).

## Product decisions applied in this round

- D2: an exemption that is expired *and* for an unknown agent now reports **EXEMPTION_EXPIRED** (the date is checked first).
- D11: date-times with fractional seconds are now **accepted**.

Neither changes the supplied data's summary. Both are covered by unit and oracle tests. See [assumptions and decisions](../assumptions-and-decisions.md).

## Mutation check

8 bugs were planted one at a time in the engine. After each one, `test_spec_oracle.py` was run, then the original was restored:

| Mutant (file: change) | Killed? |
|---|---|
| BR-13 `ladder.py`: Notify starts at day 31 instead of 30 | ✅ |
| BR-14 `ladder.py`: `expires_on < as_of` became `<=` (an exemption expiring today treated as expired) | ✅ |
| BR-03 `cleaning.py`: date-time not converted to UTC before taking the date | ✅ |
| BR-18 `people.py`: terminated owner, manager no longer used as owner contact | ✅ |
| BR-16 `scoring.py`: score cap 120 instead of 100 | ✅ |
| BR-24 `summary.py`: `ROUND_HALF_EVEN` instead of `ROUND_HALF_UP` | ✅ |
| BR-09 `cleaning.py`: repeated connector names within an agent no longer de-duplicated | ✅ (after the random generator learned to repeat names with different case or spacing) |
| BR-02 `dedupe.py`: tie-break `>=` became `>` | ⚪ equivalent mutant: the comparison key includes the row position, so two rows are never equal and the result cannot change |

7 of 7 non-equivalent mutants killed.

## Known limitations (accepted, not defects)

- **No authentication.** The spec has no auth story, and the reviewer name is typed in. Deploy behind a VPN, SSO or the proxy's basic auth ([deploy guide](../how-to/deploy.md)).
- CI has not yet run on GitHub, because the repo has not been pushed. Every CI step was run locally.
- Kubernetes manifests not provided (optional in §4). Deploy target is Docker Compose on a VM (D10).
