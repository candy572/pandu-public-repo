# Fleetwatch architecture

← [Documentation hub](README.md) · [Project README](../README.md)

Fleetwatch is a three-tier app: a React single-page app, a FastAPI service and
PostgreSQL. The one design rule that shapes everything else:

> **All business rules live in `backend/app/domain/`, a pure-Python package with
> no web or database imports.** The API, the CLI and the tests all call the
> same `run_pipeline()` function, so "two correct builds produce the same
> numbers" is checked by one golden test.

## 1. Component diagram

```mermaid
flowchart LR
    user([Governance analyst / reviewer])
    subgraph web["web container (nginx)"]
        spa["React SPA<br/>Dashboard · Register · Agent detail<br/>Review queue · Data quality · Import"]
    end
    subgraph api["api container (FastAPI + uvicorn)"]
        routes["api/routes.py<br/>REST endpoints"]
        services["services/<br/>import_service · register_service"]
        domain["domain/ (pure Python)<br/>cleaning · dedupe · people · ladder<br/>scoring · summary · pipeline"]
        dbl["db/<br/>SQLAlchemy models · session"]
        cli["cli.py<br/>summary / import"]
    end
    pg[("PostgreSQL 16<br/>Alembic migrations")]
    csv[/"data/*.csv"/]

    user --> spa
    spa -- "/api/* (proxied)" --> routes
    routes --> services
    services --> domain
    services --> dbl --> pg
    cli --> domain
    cli --> services
    csv --> cli
    csv -- "upload / auto-import" --> services
```

## 2. Layers and their rules

| Layer | Folder | Depends on | Responsibility |
|---|---|---|---|
| Domain | `app/domain` | stdlib only | BR-01..BR-24 as pure functions over dataclasses |
| Services | `app/services` | domain, db | Use cases: import (atomic replace), queries, decisions, CSV export |
| Persistence | `app/db`, `alembic/` | SQLAlchemy | Tables and migrations; no rules |
| API | `app/api` | services | HTTP validation and mapping to Pydantic schemas |
| UI | `frontend/src` | REST API | Presentation only; never recomputes a rule |

## 3. Domain class diagram

```mermaid
classDiagram
    class RuleSettings {
      +date as_of_date
      +Decimal credit_price_usd
      +str governance_mailbox
    }
    class CleanAgent {
      +str agent_id
      +str owner_email
      +date created_date / last_modified_date / last_used_date
      +str sensitivity
      +bool external_sharing
      +str authentication
      +bool write_actions
      +list~ConnectorUse~ connectors
      +int allocated_credits
      +list~str~ issues
    }
    class ConnectorUse { +str name +str risk_tier +bool in_catalog }
    class Employee { +str email +str manager_email +str employment_status }
    class ExemptionCheck { +str exemption_id +str agent_id +date expires_on +ExemptionStatus status }
    class AgentResult {
      +OwnerStatus owner_status
      +bool orphaned
      +int days_inactive
      +Stage stage
      +dict score_breakdown
      +int risk_score
      +RiskBand risk_band
      +list~str~ notice_recipients
      +list~str~ queue_reasons
      +int queue_rank
    }
    class PipelineResult { +int rows_in_file +int duplicate_rows_removed +list rejected_rows +dict summary }
    CleanAgent "1" *-- "*" ConnectorUse
    AgentResult "1" *-- "1" CleanAgent
    AgentResult "1" o-- "0..1" ExemptionCheck
    PipelineResult "1" *-- "*" AgentResult
    PipelineResult "1" *-- "*" ExemptionCheck
```

Enums: `Stage`, `RiskBand`, `OwnerStatus`, `ExemptionStatus`, `Decision` (all `StrEnum`).

## 4. Import sequence

```mermaid
sequenceDiagram
    actor A as Analyst
    participant UI as React UI
    participant R as routes.py
    participant S as import_service
    participant P as domain.pipeline
    participant DB as PostgreSQL
    A->>UI: choose 4 CSV files, Import
    UI->>R: POST /api/imports (multipart)
    R->>R: size limit per file (MAX_UPLOAD_MB)
    R->>S: import_files(session, files)  (sync endpoint, runs in thread pool)
    S->>P: run_pipeline_from_bytes(files, settings)
    P->>P: read_csv (headers checked) → dedupe (BR-02)
    P->>P: clean (BR-01, 03–09) → owner (BR-10) → ladder (BR-11–14)
    P->>P: score (BR-15–17) → notices (BR-18) → queue (BR-19–20) → summary
    P-->>S: PipelineResult
    S->>DB: pg_advisory_xact_lock (serialise concurrent imports)
    S->>DB: delete decisions of agents no longer exported (BR-21)
    S->>DB: replace agents + exemptions, insert import_run(summary)
    S-->>R: counts
    R-->>UI: 201 {rows_in_file, duplicates, rejected, ...}
    Note over S,DB: one transaction – a bad file changes nothing
```

## 5. Inactivity ladder (state diagram)

```mermaid
stateDiagram-v2
    [*] --> DataIssue: no usable date (BR-11)
    [*] --> Active: 0–29 days
    [*] --> Notify: 30–33 days
    [*] --> Warn: 34–36 days
    [*] --> Disable: 37–89 days
    [*] --> Retire: 90+ days
    Notify --> Exempt: valid exemption (BR-14)
    Warn --> Exempt: valid exemption
    Disable --> Exempt: valid exemption
    Retire --> Exempt: valid exemption
    DataIssue: Data issue
```

Stage is recomputed from scratch on every import (it is a pure function of
the files and `AS_OF_DATE`), so there are no stored transitions to migrate.

## 6. Notice routing (activity diagram, BR-18)

```mermaid
flowchart TD
    s{Stage in Notify/Warn/Disable/Retire?} -- no --> none[No notice]
    s -- yes --> o{Owner status}
    o -- Active --> oc[owner contact = owner]
    o -- Terminated --> m{owner's manager reachable?}
    m -- yes --> oc2[owner contact = that manager]
    m -- no --> nobody[owner contact = nobody]
    o -- Unknown --> nobody
    oc --> mc[manager contact = owner contact's manager, if reachable]
    oc2 --> mc
    mc --> pick
    nobody --> pick{Stage}
    pick -- Notify --> r1[owner contact]
    pick -- Warn --> r2[owner + manager contact]
    pick -- Disable/Retire --> r3[owner + manager contact + governance mailbox]
    r1 --> e{anyone left?}
    r2 --> e
    r3 --> e
    e -- no --> gm[governance mailbox]
    e -- yes --> out[lower case, unique, sorted A–Z]
```

## 7. Entity-relationship diagram

```mermaid
erDiagram
    IMPORT_RUNS {
        int id PK
        timestamptz imported_at
        json file_row_counts
        json rejected_rows
        int decisions_kept
        int decisions_dropped
        json summary "section 8, frozen at import"
    }
    AGENTS {
        string agent_id PK
        string owner_email
        string owner_status
        bool orphaned
        string stage
        int days_inactive
        int risk_score
        string risk_band
        json score_breakdown
        json issues
        json notice_recipients
        json queue_reasons
        int queue_rank
        numeric monthly_cost_usd
    }
    EXEMPTIONS {
        int id PK
        string exemption_id
        string agent_id
        date expires_on
        string status
    }
    REVIEW_DECISIONS {
        int id PK
        string agent_id
        string decision
        string reviewer
        text note
        timestamptz decided_at
    }
    AGENTS ||--o{ EXEMPTIONS : "agent_id (logical)"
    AGENTS ||--o{ REVIEW_DECISIONS : "agent_id (logical)"
```

The links are logical, not foreign keys, on purpose: agents are replaced on
every import, and decisions must survive that (BR-21). Exemptions for unknown
agents are stored too, so the data quality page can show them.

## 8. Design decisions

| Decision | Why |
|---|---|
| Store the *computed* register, not raw rows | Reads are simple indexed queries; rules run once per import, in one place |
| Summary frozen on `import_runs.summary` | BR-21 says decisions never change it; also makes `GET /api/summary` O(1) |
| Decisions append-only | Gives an audit trail for free; latest row is the current decision |
| Generic SQLAlchemy types (`JSON`, `Numeric`) | Same schema on PostgreSQL (prod, CI) and SQLite (fast local tests) |
| `Decimal` + `ROUND_HALF_UP` for money and averages | Python's `round()` is banker's rounding; the spec says half up |
| Thresholds and points as module constants next to their rule | The interview asks to "change one rule live": each rule is one obvious edit plus one test |
| No UI component/chart library | Six screens do not need one; fewer dependencies to pin and audit |
| `/api/summary` is exactly §8; dashboard extras come from `/api/dashboard` | §8 forbids extra keys, but §7 asks for total dollars on the dashboard |
| Import endpoint is a *sync* FastAPI route | The import is blocking DB work. As `async`, it blocked the event loop and two concurrent uploads deadlocked on the lock (defect F7) |
| PostgreSQL advisory lock around the import | Delete-and-insert from two uploads must not interleave. The lock is transaction-scoped, so it is released on commit or rollback |
| Enum-typed query parameters | `?stage=Bogus` returns 422 instead of a silent empty table (F4) |

## 9. Non-functional concerns

| Concern | How it is handled |
|---|---|
| Robust import | Parsers return `(value, issue)` and never raise on bad values; only structural problems (not UTF-8, missing columns) return 422, and nothing is written |
| Performance | 311 rows import in well under a second; queries use indexes on filter/sort columns |
| Logging | One format to stdout (`app/logging_config.py`); every request logged with id, status and duration; `X-Request-ID` echoed |
| Errors | Unhandled exceptions return a generic 500; the stack trace stays in the log |
| Configuration | Environment variables with safe defaults (`app/config.py`, `.env.example`) |
| Concurrency | Imports serialised by an advisory lock; reads are unaffected; tested with parallel uploads on PostgreSQL |
| Security | No secrets committed; upload size limit; CORS allow-list; CSV export guards against formula injection; LIKE wildcards escaped in search; nginx security headers; non-root API container; pip-audit, npm audit and Trivy in CI |
| Reproducibility | All dependencies pinned (`requirements*.txt`, `package-lock.json`); migrations via Alembic |
