# How to configure Fleetwatch

← [Documentation hub](../README.md) · [Project README](../../README.md)

All configuration comes from environment variables (12-factor). Docker Compose reads them from `.env`; copy `.env.example` to start. Every variable has a safe default.

## Business-rule settings (BUILD_SPEC §6)

| Variable | Default | Used by |
|---|---|---|
| `AS_OF_DATE` | `2026-12-15` | "Today" for every date rule (BR-04, BR-11, BR-14). Never the system clock, so results are reproducible |
| `CREDIT_PRICE_USD` | `0.01` | Dollar figures (BR-24) |
| `GOVERNANCE_MAILBOX` | `ai-governance@kestrelridge.example` | Notice recipients (BR-18) |

A change takes effect at the **next import**: the summary is frozen on each import run. Restart the API, then re-import.

## Application settings

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://fleetwatch:fleetwatch@localhost:5432/fleetwatch` | Compose sets this for you. `sqlite:///./file.db` works for local runs |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `WEB_CONCURRENCY` | `4` | uvicorn worker processes. 4 workers keep read p95 under 500 ms at 50 concurrent users (k6) |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated. Not needed behind nginx (same origin) |
| `MAX_UPLOAD_MB` | `10` | Per-file upload limit; larger files get HTTP 413 |
| `AUTO_IMPORT_DIR` | *(empty = off)* | A folder of the four CSVs, imported at start-up **only if the register is empty** |

## Compose-only settings

| Variable | Default | Notes |
|---|---|---|
| `POSTGRES_DB` / `POSTGRES_USER` | `fleetwatch` | |
| `POSTGRES_PASSWORD` | `fleetwatch` | **Change this** for anything except a laptop |
| `API_PORT` | `8000` | Host port for the API. In production, don't publish it (see [deploy](deploy.md)) |
| `WEB_PORT` | `8080` | Host port for the web app |

## Changing a rule *value* rather than a setting

Point tables and thresholds (BR-11, BR-16, BR-17) are code constants, not environment variables, on purpose. Changing one is a reviewed code change. See [change a business rule](change-a-business-rule.md).
