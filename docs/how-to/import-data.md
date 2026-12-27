# How to import data

← [Documentation hub](../README.md) · [Project README](../../README.md)

Every import needs **all four** files (decision A17): `agents.csv`, `employees.csv`, `connectors.csv` and `exemptions.csv`. An import **replaces the whole register atomically**. If anything fails (a missing column, non-UTF-8 text, a file that is too large), nothing changes.

Reviewer decisions are kept for agents that are still in the new export. Decisions for agents that dropped out are deleted (decision D5). The import response reports both counts.

## Four ways to import

| Way | Command |
|---|---|
| Web UI | **Import** page, then choose the four files, then **Import** |
| API | `curl -X POST http://localhost:8080/api/imports -F agents=@agents.csv -F employees=@employees.csv -F connectors=@connectors.csv -F exemptions=@exemptions.csv` |
| CLI (on the server) | `docker compose exec api python -m app.cli import /data` |
| Auto at start-up | Set `AUTO_IMPORT_DIR` to a folder. It is used **only when the register is empty** |

## What you get back

```json
{ "import_id": 3, "rows_in_file": 311, "duplicate_rows_removed": 11,
  "rejected_rows": 0, "agents_in_register": 300, "issues_logged": 81,
  "exemptions_read": 13, "decisions_kept": 1, "decisions_dropped": 0 }
```

The **Data quality** page shows what the cleaning did: issue counts, rejected rows (with their row numbers) and every exemption with its status.

## Errors

| HTTP | Cause | Fix |
|---|---|---|
| 422 `agents.csv is missing columns: …` | A header is missing or misspelled. Headers are trimmed and case-insensitive | Compare with BUILD_SPEC §4 |
| 422 `employees.csv is not valid UTF-8` | The file was saved as ANSI or Latin-1 | Re-save as UTF-8 (a BOM is fine) |
| 422 `field required` | One of the four files was not sent | Send all four |
| 413 | A file is over `MAX_UPLOAD_MB` | Raise the limit, and the reverse proxy limit too |

Bad *values* never fail an import. They become issue codes (BR-03..BR-09).
