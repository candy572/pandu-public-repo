# Test strategy

← [Documentation hub](../README.md) · [Project README](../../README.md)

BUILD_SPEC §11 gives 30% of the marks to *correct results against our own calculation*, and warns that the app may be run on a **fresh data pack**. So the strategy is built around one question: *would a different correct implementation of the spec produce the same numbers on any input?*

## Test levels

| Level | Location | What it proves | Runs in CI |
|---|---|---|---|
| Rule unit tests | `backend/tests/test_cleaning.py`, `test_dedupe_and_ladder.py`, `test_people_scoring.py` | Each BR-xx, with every edge case §6 calls out (boundaries 29/30, 33/34, 36/37, 89/90; ties; blank vs. invalid) | ✅ |
| Golden test | `test_pipeline_golden.py` | The full §8 summary for the supplied data, value by value, plus spot checks on named agents | ✅ |
| **Spec oracle** | `spec_oracle.py`, `test_spec_oracle.py` | A second, independent, deliberately naive implementation of §6, written from the spec text and not from the engine. The engine and the oracle must agree on the supplied data **and on 300 randomly generated data packs** full of dirty values | ✅ |
| API tests | `test_api.py`, `test_api_edge.py` | Every endpoint through real Alembic migrations on PostgreSQL. Also hostile input: bad enums, paging past the end, oversized and non-UTF-8 uploads, formula injection, concurrent imports | ✅ (PostgreSQL service) |
| Summary diff | CI step | `app.cli summary` equals the committed `results/summary.json` | ✅ |
| Stack smoke | CI `images` job | `docker compose up` from a clean checkout serves the same summary through nginx | ✅ |
| Browser E2E | `e2e/test_ui.py` (Playwright) | Every §7 screen and US-1..US-8 in real Chromium, with no console errors | ✅ |
| Frontend unit | `frontend/src/format.test.ts` | Number, money and date formatting | ✅ |
| Security static | `docker-compose.security.yml`: gitleaks, semgrep, hadolint, trivy-config, trivy-fs | No secrets, no SAST findings, clean Dockerfiles and IaC, no vulnerable dependencies | ✅ (`security` job) |
| Security dynamic | `zap-baseline`, `zap-api`, `trivy-images` | No FAIL rule under OWASP ZAP's passive and active attacks; no fixable image CVEs | ✅ |
| API fuzzing | `schemathesis` | No 5xx and the OpenAPI contract holds over thousands of generated and stateful requests | ✅ |
| Load | `perf/load.js` (k6) | 50 concurrent users + imports: < 1% errors, read p95 < 500 ms, import p95 < 5 s | ✅ |
| Mutation check | manual | The oracle tests *fail* when a bug is planted in a rule | manual |
| Manual exploratory | [manual test plan](manual-test-plan.md) | Usability and things automation can't judge | before release |

## Why an oracle and random packs

A golden file only proves the engine matches *itself* on *one* input. The oracle is written in a different style: plain loops instead of dataclasses, its own date parsing, its own ordering. Where the two disagree, one of them misread the spec. Checking the spec decides which one is wrong. Random packs then mix in what the supplied data lacks, such as fractional seconds, BOM headers, mixed-case ids, blank ids, ties on `exported_at`, unknown connectors and expired-and-unknown exemptions, so the agreement holds beyond the supplied data.

## Test data

- `data/*.csv`: the supplied pack. It must never be edited, because tests read it as given.
- Synthetic rows from `conftest.make_row()` and `employee()` for unit tests.
- Random packs from `test_spec_oracle._random_pack(seed)`. These are reproducible: a failing seed is printed and can be re-run.

## Entry and exit criteria for a release

- All automated suites green on PostgreSQL. Coverage ≥ 90% (currently 97%).
- `results/summary.json` unchanged, or every change explained by a rule change.
- pip-audit and npm audit report 0 vulnerabilities.
- The manual test plan has been run, with no open Critical or High defects.
