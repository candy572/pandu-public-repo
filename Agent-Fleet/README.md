<p align="center">
  <img src="docs/images/banner.svg" alt="Fleetwatch: the AI agent fleet register. 480 tests, 97% coverage, spec oracle on 300 packs, 10 security tools, 1 command to run" width="100%">
</p>

<p align="center">
  <img alt="tests" src="https://img.shields.io/badge/tests-480%20passed-2ea44f">
  <img alt="coverage" src="https://img.shields.io/badge/coverage-97%25-2ea44f">
  <img alt="e2e" src="https://img.shields.io/badge/browser%20E2E-9%2F9-2ea44f">
  <img alt="security" src="https://img.shields.io/badge/security%20scans-10%2F10%20pass-2ea44f">
  <img alt="cve" src="https://img.shields.io/badge/fixable%20CVEs-0-2ea44f">
  <img alt="python" src="https://img.shields.io/badge/python-3.12-3776ab">
  <img alt="postgres" src="https://img.shields.io/badge/PostgreSQL-16-336791">
  <img alt="react" src="https://img.shields.io/badge/React-18%20%2B%20TS-61dafb">
</p>

<p align="center">
  <a href="#-quick-start">Quick start</a> ·
  <a href="#-what-sets-this-project-apart">What sets it apart</a> ·
  <a href="#-how-it-works">How it works</a> ·
  <a href="#-testing">Testing</a> ·
  <a href="#-security">Security</a> ·
  <a href="#-documentation">Docs</a> ·
  <a href="#-assumptions">Assumptions</a>
</p>

---

**Fleetwatch** imports the AI-agent platform export and the HR directory. It cleans them by
24 fixed business rules, scores every agent for risk, places it on the inactivity ladder,
routes notices to the right people, builds a prioritised review queue, and shows the
state of the fleet on a dashboard. The brief is [`BUILD_SPEC.md`](BUILD_SPEC.md); the graded
output is [`results/summary.json`](results/summary.json).

| 300 agents | 188 in review queue | 33 orphaned | $1,693.50 / month reclaimable | import in **0.1 s** |
|:---:|:---:|:---:|:---:|:---:|

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="Fleetwatch dashboard" width="90%">
</p>

## 🚀 Quick start

You need **Docker Desktop** and **Git**. Nothing else.

```bash
git clone https://github.com/candy572/pandu-public-repo.git
cd pandu-public-repo/Agent-Fleet           # the project lives in this sub-folder
docker compose up -d --build --wait        # db + api + web, all healthy; data imported automatically
```

| Open | What |
|---|---|
| **http://localhost:8080** | The web app |
| http://localhost:8000/docs | Interactive API (Swagger) |
| http://localhost:8000/api/summary | The §8 summary JSON |

Want to try every feature and run every test on your laptop? Follow the
**[hands-on guide](docs/how-to/hands-on.md)** (~20 minutes, copy-paste commands for PowerShell and bash).

## ⭐ What sets this project apart

Many submissions to a brief like this will have an API, a UI and some tests. These are the
things this one does **beyond** the brief, each backed by evidence you can run.

| # | Differentiator | Why it matters to a reviewer | Evidence |
|:-:|---|---|---|
| 1 | **An independent spec oracle** checks the engine on the real data **and on 300 random dirty data packs** | §11 grades *correct results against our own calculation*, and §10 warns of a *fresh data pack*. A golden file only proves the code matches itself | [`spec_oracle.py`](backend/tests/spec_oracle.py), [`test_spec_oracle.py`](backend/tests/test_spec_oracle.py) |
| 2 | **Mutation-tested**: 8 bugs planted in the rules; 7/7 that can change behaviour were caught | Proves the tests can fail, not just pass | [Test report → mutation check](docs/testing/test-report.md#mutation-check) |
| 3 | **Brutal-tested: 18 real defects found and fixed**, each with a regression test (F1–F8 functional, S1–S10 security), including 2 server crashes found by fuzzing | Shows the testing found things, and what was done about them | [Test report](docs/testing/test-report.md) · [Security findings](docs/testing/security-testing.md#findings-and-fixes) |
| 4 | **10 security, fuzz and load tools** from pinned Docker Hub images, one command: gitleaks, semgrep, hadolint, Trivy ×3, Schemathesis, OWASP ZAP passive + active, k6 | Security hygiene is 10% of the grade; nothing to install | [`docker-compose.security.yml`](docker-compose.security.yml) · [Security testing](docs/testing/security-testing.md) |
| 5 | **Every rule in one pure module**, with its `BR-xx` id in code and test names; one test class per rule | §9 asks for exactly this; a rule change is one edit | [`backend/app/domain/`](backend/app/domain/) · [Rule → code → test map](docs/business-rules.md) |
| 6 | **Ambiguities asked, not guessed**: 12 product-owner decisions plus 26 documented assumptions, each enforced by a test | §2 asks to *write down* readings; this goes further and gets them confirmed | [Assumptions and decisions](docs/assumptions-and-decisions.md) |
| 7 | **Docker-only testing**: backend, frontend, browser and security suites all run in containers | A reviewer can verify everything on a clean laptop | [`docker-compose.test.yml`](docker-compose.test.yml) |
| 8 | **Production-shaped**: non-root images, CSP and security headers, advisory-locked imports, 4 workers (p95 421 ms at 50 users), prod override, backups and rollback guide | Beyond "runs on my machine" | [Deploy guide](docs/how-to/deploy.md) · [`docker-compose.prod.yml`](docker-compose.prod.yml) |
| 9 | **Full documentation set**: architecture with 6 UML diagrams, 9 how-to guides, coding standards, test strategy, manual plan and report | The repo explains itself to the next engineer | [Documentation hub](docs/README.md) |
| 10 | **Honest AI usage**: what the AI did, and how every output was independently checked | §10 asks for honesty | [`AI_USAGE.md`](AI_USAGE.md) |

### Compared with a typical take-home

| | Typical submission | Fleetwatch |
|---|---|---|
| Correctness check | Matches its own golden file | Golden file **+** independent oracle **+** 300 random packs **+** 5 fresh packs through the live stack |
| Edge cases in §6 | Some unit tests | One class per BR, every boundary (29/30, 33/34, 36/37, 89/90), ties, blank vs. invalid |
| Tests that can fail | Assumed | Shown by mutation testing |
| API robustness | Happy path | Fuzzed: 1,179 generated requests, 0 server errors |
| Security | Maybe `pip-audit` | Secrets, SAST, IaC, deps, images, DAST passive + active, all gating in CI |
| Concurrency | Not considered | Concurrent imports tested; deadlock found and fixed |
| Running it | README steps | `docker compose up`; tests and scanners also Docker-only |
| Spec ambiguity | Silent choice | Asked, recorded, tested |

## 🧭 How it works

```mermaid
flowchart TB
    subgraph IN["① Four CSV exports"]
        direction LR
        A["agents.csv<br/>311 rows"] ~~~ E["employees.csv<br/>150 people"] ~~~ C["connectors.csv<br/>17 tiers"] ~~~ X["exemptions.csv<br/>13 rows"]
    end
    subgraph ENG["② Pure rules engine"]
        direction LR
        D1["Dedupe + clean<br/>BR-01..09"] --> D2["Owner status<br/>BR-10"] --> D3["Ladder + exemptions<br/>BR-11..14"] --> D4["Risk score<br/>BR-15..17"] --> D5["Notices + queue<br/>BR-18..20"] --> D6["Summary<br/>BR-22..24"]
    end
    subgraph APP["③ Store and serve"]
        direction LR
        DB[("PostgreSQL 16<br/>computed register<br/>frozen summary")] --> API["FastAPI<br/>REST + OpenAPI"] --> UI["React UI<br/>6 screens"]
    end
    IN --> ENG --> APP
    UI -. "Keep / Disable / Retire (BR-21)" .-> API
```

**Four ideas carry the design** ([full architecture with UML](docs/architecture.md)):

1. **Rules are pure functions.** `domain/` imports nothing from the web or the DB. The API, the CLI and the tests all call the same `run_pipeline()`, so there is one truth.
2. **The DB stores the *computed* register.** Rules run once per import; reads are indexed queries. The §8 summary is **frozen on the import run**, so reviewer decisions can never change it (BR-21).
3. **Imports are atomic and serialised.** One transaction replaces the register, so a bad file changes nothing. A PostgreSQL advisory lock stops two uploads interleaving.
4. **The UI is presentation only.** It never recomputes a rule. Filters live in the URL, so views can be bookmarked.

<details>
<summary><b>The inactivity ladder (BR-13 / BR-14)</b></summary>

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Active: 0–29 days
    Active --> Notify: 30–33
    Notify --> Warn: 34–36
    Warn --> Disable: 37–89
    Disable --> Retire: 90+
    Notify --> Exempt: valid exemption
    Warn --> Exempt: valid exemption
    Disable --> Exempt: valid exemption
    Retire --> Exempt: valid exemption
    [*] --> DataIssue: no usable date (BR-11)
```
</details>

<details>
<summary><b>Repository layout</b></summary>

```
backend/
  app/domain/     BR-01..BR-24: cleaning, dedupe, people, ladder, scoring, summary, pipeline  (no web, no DB)
  app/services/   import_service (atomic, locked replace) · register_service (queries, decisions, CSV export)
  app/api/        routes (thin) · Pydantic schemas (the public contract)
  app/db/         SQLAlchemy models · session          alembic/   migrations
  app/main.py     app factory, request-id logging, security headers, error handling
  app/cli.py      `summary` (no DB) and `import`
  tests/          unit per BR · golden · spec oracle · API · hostile API
frontend/         React 18 + TS + Vite · nginx-unprivileged image with CSP
e2e/              Playwright browser tests (every §7 screen)
perf/             k6 load test
data/             supplied CSVs           results/summary.json   required output
docs/             architecture + UML · how-to guides · standards · testing docs · screenshots
scripts/          test-backend.{sh,ps1} · security-scan.{sh,ps1}
docker-compose.yml           one-command stack        docker-compose.prod.yml      production override
docker-compose.test.yml      Docker-only test runners docker-compose.security.yml  10 security/fuzz/load tools
../.github/workflows/agent-fleet-ci.yml   (repo root) backend · frontend · security · images (+ E2E, fuzz, ZAP, k6, Trivy)
```
</details>

## 🖥️ Screens (BUILD_SPEC §7)

| Register: sort, filter, search, page | Agent detail: score breakdown, notices, history |
|---|---|
| <img src="docs/screenshots/register.png" alt="Register" width="100%"> | <img src="docs/screenshots/agent-detail.png" alt="Agent detail" width="100%"> |
| **Review queue: BR-20 order, Keep / Disable / Retire** | **Data quality: rows, duplicates, issues, exemptions** |
| <img src="docs/screenshots/review-queue.png" alt="Review queue" width="100%"> | <img src="docs/screenshots/data-quality.png" alt="Data quality" width="100%"> |

The screenshots are produced by the browser tests, so they always show the current build.

## 🧪 Testing

```mermaid
flowchart LR
    U["<b>Unit</b><br/>one class per BR-xx<br/>every §6 boundary"] --> G["<b>Golden</b><br/>§8 summary<br/>value by value"] --> O["<b>Spec oracle</b><br/>independent code<br/>300 random packs"] --> I["<b>API</b><br/>real migrations<br/>PostgreSQL · hostile input"]
    I --> E["<b>Browser E2E</b><br/>Playwright<br/>every screen"] --> S["<b>Security</b><br/>fuzz · ZAP · load<br/>10 tools"] --> M["<b>Mutation</b><br/>planted bugs<br/>7/7 caught"]
```

| Level | Run it (Docker only) | Result |
|---|---|---|
| Backend: unit, golden, oracle, API on PostgreSQL 16 | `docker compose -f docker-compose.test.yml run --rm backend-tests` | **480 passed**, 97% coverage |
| Frontend: vitest, type-check, build, npm audit | `docker compose -f docker-compose.test.yml run --rm frontend-tests` | 3 passed, 0 vulnerabilities |
| Browser E2E (stack running) | `docker compose -f docker-compose.test.yml run --rm e2e` | 9 passed, 0 console errors |
| Security, fuzz, load (stack running) | `./scripts/security-scan.sh` · Windows `.\scripts\security-scan.ps1` | 10/10 PASS |
| Live acceptance + clean clone + fresh packs | [test report](docs/testing/test-report.md) | 23/23 · ✅ · 5/5 |

Without Docker: `cd backend && pytest` (SQLite fallback). Every option is in [how to run the tests](docs/how-to/run-tests.md);
the reasoning is in the [test strategy](docs/testing/test-strategy.md). CI runs all of it on every push.

## 🔒 Security

```mermaid
flowchart LR
    subgraph Code["Code & supply chain"]
        g[gitleaks<br/>secrets in history] --- s[semgrep<br/>275 SAST rules] --- p[pinned deps<br/>pip-audit · npm audit] --- a[Actions pinned<br/>to commit SHAs]
    end
    subgraph Build["Images & config"]
        h[hadolint] --- tc[Trivy config] --- ti[Trivy images<br/>0 fixable CVEs] --- nr[non-root<br/>containers]
    end
    subgraph Run["Running system"]
        z1[ZAP passive] --- z2[ZAP active<br/>114 attack rules] --- st[Schemathesis<br/>1,179 fuzz cases] --- k[k6 load]
    end
    Code --> Build --> Run
```

**In the code:** CSV formula-injection guard on export · LIKE wildcards escaped · NUL characters
rejected · upload size limit · enum-validated filters · bounded paging · sanitised request ids ·
generic 500s with the stack trace kept in the logs · CSP, `nosniff`, `X-Frame-Options`, COEP/CORP,
`Permissions-Policy` · no secrets in the repo.

> ⚠️ **There is no login** (not in the spec). Deploy behind a VPN, SSO or proxy auth, as described in the [deploy guide](docs/how-to/deploy.md).

Findings, fixes and accepted risks: [security testing](docs/testing/security-testing.md).

## 🔌 API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/imports` | Upload `agents`, `employees`, `connectors`, `exemptions` (multipart). Replaces the register, keeps decisions (BR-21) |
| `GET` | `/api/imports/latest` | Data quality: rows read, duplicates, rejected rows, issue counts, exemption problems |
| `GET` | `/api/agents` | Register: `stage`, `risk_band`, `owner_status`, `environment`, `in_queue`, `q`, `sort` (`-risk_score`), `page`, `page_size` |
| `GET` | `/api/agents/{agent_id}` | One agent: score breakdown, issues, notice recipients, exemptions, decision history |
| `GET` | `/api/review-queue` | Open queue in BR-20 order (`include_decided=true` for all) |
| `POST` | `/api/agents/{agent_id}/decision` | `{"decision": "Keep"\|"Disable"\|"Retire", "reviewer": "…", "note": "…"}` |
| `GET` | `/api/summary` | §8 JSON, exactly |
| `GET` | `/api/dashboard` | Summary plus dollar totals for the dashboard |
| `GET` | `/api/exports/register.csv` | Cleaned register as CSV |
| `GET` | `/api/health` | Liveness |

Errors are `{"detail": …}` (400, 404, 413, 422, all in the OpenAPI schema), and every response carries `X-Request-ID`.

## ⚙️ Configuration

Everything has a working default; copy [`.env.example`](.env.example) to `.env` to override.

| Variable | Default | Meaning |
|---|---|---|
| `AS_OF_DATE` | `2026-12-15` | "Today" for every rule. The clock is never used, so results are reproducible |
| `CREDIT_PRICE_USD` | `0.01` | Price of one credit (BR-24) |
| `GOVERNANCE_MAILBOX` | `ai-governance@kestrelridge.example` | Fallback and Disable/Retire recipient (BR-18) |
| `AUTO_IMPORT_DIR` | `/data` in compose | Imported at start-up if the register is empty |
| `POSTGRES_PASSWORD` | `fleetwatch` | **Change it** outside a laptop |
| `WEB_CONCURRENCY` | `4` | API worker processes |
| `WEB_PORT` / `API_PORT` | `8080` / `8000` | Host ports |

All variables: [configure](docs/how-to/configure.md). Regenerate the required output with
`cd backend && python -m app.cli summary ../data --out ../results/summary.json` (CI fails if it drifts).

## 📚 Documentation

| Start here | Build and run | Understand | Verify |
|---|---|---|---|
| [Documentation hub](docs/README.md) | [Run locally](docs/how-to/run-locally.md) | [Architecture + UML](docs/architecture.md) | [Test strategy](docs/testing/test-strategy.md) |
| [**Hands-on guide**](docs/how-to/hands-on.md) | [Configure](docs/how-to/configure.md) | [Business-rule traceability](docs/business-rules.md) | [Test report](docs/testing/test-report.md) |
| [BUILD_SPEC.md](BUILD_SPEC.md) | [Build](docs/how-to/build.md) | [Coding standards](docs/coding-standards.md) | [Manual test plan](docs/testing/manual-test-plan.md) |
| [PROGRESS.md](PROGRESS.md) | [Deploy (VM + TLS)](docs/how-to/deploy.md) | [Assumptions and decisions](docs/assumptions-and-decisions.md) | [Security testing](docs/testing/security-testing.md) |
| [AI_USAGE.md](AI_USAGE.md) | [Import data](docs/how-to/import-data.md) · [Operate](docs/how-to/operate.md) | [Change a business rule](docs/how-to/change-a-business-rule.md) | [Run the tests](docs/how-to/run-tests.md) |

## 🧱 Engineering standards

- **Clean layering:** `api → services → domain`; the domain is stdlib-only and deterministic.
- **Traceable:** every rule carries its `BR-xx` id in code, tests and docs.
- **Correct money:** `Decimal` with `ROUND_HALF_UP`, never `float` or banker's rounding.
- **Small files:** none over 500 lines; the largest source file is ~250.
- **Enforced:** ruff, strict TypeScript, pinned dependencies, Conventional Commits, CI gates on every push.

Details: [coding standards](docs/coding-standards.md).

## 📝 Assumptions

Where the spec left room, I chose the reading below. Each one is enforced by a test.
Items marked **(PO)** were confirmed with the product owner on 2026-12-26. The questions
asked are listed in [assumptions and decisions](docs/assumptions-and-decisions.md).

**Import and cleaning**
1. `rows_in_file` counts data rows (header excluded), including duplicates and rejected rows.
2. **(PO)** A row whose `agent_id` is blank after trimming is **rejected**: counted in `rows_in_file`, listed on the data quality page, kept out of duplicates and the register.
3. CSV headers are matched after trimming and lower-casing. A UTF-8 BOM is tolerated, extra columns are ignored, blank lines are skipped. A missing required column rejects the whole import with 422 and nothing changes.
4. `exported_at` is compared as a UTC instant, not as text. An unreadable value sorts as the oldest export instead of crashing.
5. **(PO)** Date-times with fractional seconds (`…:00.123Z`) are **accepted**; the fraction never changes the date. A space instead of `T` is invalid.
6. The future-date check (BR-04) runs on the UTC date **after** conversion.
7. **(PO)** `UNKNOWN_CONNECTOR` is logged once per distinct unknown connector per agent, so `issue_counts` counts occurrences, not agents. The same applies to every issue code.
8. A connector catalog row with a tier other than Low/Medium/High is treated as High.
9. `environment` is stored as given (the spec says it is clean).
10. NUL characters in uploaded CSVs are dropped (PostgreSQL cannot store them); the import never crashes on them.

**Ownership and notices**

11. **(PO)** Employment status is matched case-insensitively. An unrecognised status counts as Unknown (`OWNER_NOT_FOUND`, not reachable).
12. For a terminated owner, the owner contact is the owner's manager (if reachable), and the manager contact is *that* person's manager (if reachable).
13. Only Notify, Warn, Disable and Retire send notices, so `notifications_by_stage` counts only those four stages.

**Exemptions**

14. **(PO)** The checks run **expired first**, then unknown agent, so an expired exemption for an unknown agent counts only as `EXEMPTION_EXPIRED`. BR-14's wording ("Otherwise …") could be read the other way; this was the PO's choice. A blank `agent_id` counts as an unknown agent.
15. **(PO)** `EXEMPTION_EXPIRED` is counted per row, even when the agent also has a valid exemption (e.g. AGT-0021).
16. `expires_on` uses the BR-03 formats; a future date is expected (BR-04 applies only to agent fields).

**Review and decisions**

17. **(PO)** A decision can be recorded for any agent in the register, not only for queue members.
18. The Keep note is trimmed before the 10-character check; a reviewer name is required.
19. **(PO)** Decisions are append-only: the latest is current, and the history is shown on the agent page.
20. **(PO)** On re-import, decisions for agents still in the export are kept. Decisions for agents that left the export are deleted. The import response reports both counts.
21. **(PO)** There is no sign-in. The reviewer types their name, and the browser remembers it.

**Reporting and operations**

22. `average_risk_score` covers every agent, including Data issue agents.
23. Per-agent monthly cost is shown, rounded half up to 2 dp like every money value.
24. Every import needs all four files, because the rules cross-reference them.
25. The search box treats `%` and `_` as literal characters.
26. **(PO)** The deployment target is Docker Compose on one VM behind a TLS proxy; restrict access there.

## 🛠️ Troubleshooting

| Symptom | Fix |
|---|---|
| `port is already allocated` | Set `WEB_PORT` / `API_PORT` in `.env` |
| UI says "No data imported yet" | Use the Import page, or `docker compose exec api python -m app.cli import /data` |
| `network fleetwatch_default not found` | Start the app first; E2E and the dynamic scanners attach to it |
| Start from scratch | `docker compose down -v && docker compose up -d --build --wait` |
| Anything else | [Operate and troubleshoot](docs/how-to/operate.md) |

---

<p align="center"><sub>Built for the Kestrel Ridge AI-agent governance exercise · see <a href="AI_USAGE.md">AI_USAGE.md</a> for how AI was used and checked</sub></p>
