# How to run Fleetwatch locally

← [Documentation hub](../README.md) · [Project README](../../README.md)

## Option A: everything in Docker (recommended)

You need Docker Desktop or Docker Engine with Compose v2.

```bash
git clone https://github.com/candy572/pandu-public-repo.git && cd pandu-public-repo/Agent-Fleet
cp .env.example .env          # optional: every value has a default
docker compose up --build     # first run takes ~2 minutes
```

| URL | What |
|---|---|
| http://localhost:8080 | The web app |
| http://localhost:8000/docs | Interactive API docs (Swagger) |
| http://localhost:8000/api/health | Health check |

On first start the API applies the database migrations. If the register is empty, it then imports `./data/*.csv` automatically (`AUTO_IMPORT_DIR=/data`), so the dashboard has data right away.

Stop with `Ctrl+C`, or with `docker compose down`. Add `-v` to also delete the database volume.

## Option B: backend and UI on your machine (hot reload)

You need Python 3.12, Node 20+, and a database: either the PostgreSQL from compose or SQLite.

### 1. Database

```bash
docker compose up -d db                          # PostgreSQL on localhost:5432
# or skip Docker entirely:
export DATABASE_URL=sqlite:///./fleetwatch.db    # PowerShell: $env:DATABASE_URL="sqlite:///./fleetwatch.db"
```

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head                 # create / upgrade the schema
python -m app.cli import ../data     # load the supplied exports
uvicorn app.main:app --reload        # http://localhost:8000
```

### 3. Frontend

```bash
cd frontend
npm ci
npm run dev                          # http://localhost:5173, proxies /api to :8000
```

## Compute the summary only (no database, no server)

```bash
cd backend
python -m app.cli summary ../data --out ../results/summary.json
```

This is the BUILD_SPEC §8 output. CI checks that it matches the committed `results/summary.json`.
