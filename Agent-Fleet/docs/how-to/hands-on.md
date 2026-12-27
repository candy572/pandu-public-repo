# Hands-on: run and test Fleetwatch on your laptop

← [Documentation hub](../README.md) · [Project README](../../README.md)

About 20 minutes. Every command runs in **Windows PowerShell** from the repo folder. On
macOS/Linux use the same commands with `/` instead of `\` and the `.sh` scripts.

## Step 0. What you need

| Tool | Why | Check |
|---|---|---|
| Docker Desktop, running, with **4 GB+ memory** (Settings, then Resources) | Runs the app, the database and every test tool | `docker version` shows a *Server* section |
| Git | To clone the repo | `git --version` |

Nothing else. Python, Node, Playwright, ZAP, Trivy and the rest come as Docker images. The
first run downloads about 3 GB of images; later runs are quick.

## Step 1. Get the code and start the app

```powershell
git clone https://github.com/candy572/pandu-public-repo.git
cd pandu-public-repo\Agent-Fleet
docker compose up -d --build --wait     # ~2 min first time; ends when all 3 containers are healthy
docker compose ps                       # db, api, web: all "healthy"
```

Open **http://localhost:8080**. The supplied data was imported automatically.

## Step 2. Try it by hand (5 minutes)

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

The full manual checklist is in [manual test plan](../testing/manual-test-plan.md).

## Step 3. Run the automated tests

```powershell
docker compose -f docker-compose.test.yml run --rm backend-tests    # ~1 min: expect "480 passed", coverage 97%
docker compose -f docker-compose.test.yml run --rm frontend-tests   # expect "3 passed", "built", "0 vulnerabilities"
docker compose -f docker-compose.test.yml run --rm e2e              # expect "9 passed"; screenshots in docs\screenshots\
docker compose -f docker-compose.test.yml down                      # remove the test database
```

Run one backend file or test:
`docker compose -f docker-compose.test.yml run --rm -e PYTEST_ARGS="tests/test_api_edge.py -k nul" backend-tests`.

## Step 4. Run the security, fuzz and load tests

```powershell
.\scripts\security-scan.ps1            # all 10 tools, ~10 min. Or: -Mode static / -Mode dynamic
```

Each tool prints `PASS` or `FAIL`. Logs go to `reports\<tool>.log`, and the ZAP HTML reports to
`reports\zap\baseline.html` and `reports\zap\api-scan.html` (open them in a browser). Run a
single tool with `docker compose -f docker-compose.security.yml run --rm <tool>`.
The tools are listed in [security testing](../testing/security-testing.md).

If PowerShell refuses to run scripts, allow them for this window only:
`Set-ExecutionPolicy -Scope Process Bypass`.

## Step 5. Reset when you are done

The browser tests and the scanners import files and record decisions. Return to a clean,
freshly imported register with:

```powershell
docker compose down -v; docker compose up -d --wait
```

Stop everything: `docker compose down -v`.

## If something goes wrong

| Problem | Fix |
|---|---|
| `port is already allocated` (8080, 8000 or 5433) | Stop what uses it, or set `WEB_PORT` / `API_PORT` in a `.env` file |
| `network fleetwatch_default not found` | Start the app first (Step 1): e2e and the dynamic scanners attach to it |
| e2e or k6 fail right after other tests | Reset the data (Step 5), then re-run. They expect the supplied data pack |
| A scanner is slow on its first run | It is downloading its image or vulnerability database. Later runs use the cache |
| `docker` errors such as "Internal Server Error" | Restart Docker Desktop and wait until it says *Running* |
