# How to operate and troubleshoot

← [Documentation hub](../README.md) · [Project README](../../README.md)

## Health

| Check | Command |
|---|---|
| Containers | `docker compose ps` (all `healthy`) |
| API | `curl -fs http://localhost:8080/api/health` returns `{"status":"ok"}` |
| Last import | `curl -fs http://localhost:8080/api/imports/latest` |
| Schema version | `docker compose exec db psql -U fleetwatch -tAc "select version_num from alembic_version"` |

## Logs

The API logs one line per request to stdout:

```
… INFO app.domain.pipeline pipeline finished rows=311 duplicates=11 rejected=0 agents=300 queue=188
… INFO app.services.import_service import 3 stored agents=300 decisions_kept=1 decisions_dropped=0 in 0.15s
… INFO app.http request_id=3f2a9c1b7e04 method=POST path=/api/imports status=201 duration_ms=182.4
```

- Read them with `docker compose logs -f api`.
- Every response carries an `X-Request-ID` header. Send your own and it is echoed back, which makes it easy to match a user's report to a log line.
- Unexpected errors are logged with a full stack trace. The client gets a generic `{"detail": "Internal server error"}` with no internals; the `X-Request-ID` header ties it to the log line.
- Set `LOG_LEVEL=DEBUG` for more detail.

## Common problems

| Symptom | Cause | Fix |
|---|---|---|
| Dashboard shows "⚠ No data imported yet" | Register empty and auto-import off | Import the files (see [import data](import-data.md)) |
| API container restarting | DB not reachable, or a migration failed | Check `docker compose logs api` and `docker compose logs db` |
| `password authentication failed` after changing `.env` | The PostgreSQL volume keeps its first password | Change it in psql (`ALTER USER`), or `down -v` if the data can go |
| Upload fails with 413 | File over `MAX_UPLOAD_MB` or over the proxy limit | Raise both |
| Numbers look wrong for "today" | `AS_OF_DATE` not what you expect | Set it, restart the API, re-import (the summary is frozen per import) |
| Port 8080/8000/5432 already in use | Another service | Set `WEB_PORT` / `API_PORT` in `.env`, or stop that service |
| Two people imported at once | Fine: imports are serialised by a database lock and the last one wins | — |

## Reset everything (destroys data)

```bash
docker compose down -v && docker compose up -d --build
```
