# Coding standards

← [Documentation hub](README.md) · [Project README](../README.md)

These are the conventions this codebase follows. Most are enforced by a tool
in CI. The rest are checked in review.

## 1. General

| Rule | Enforced by |
|---|---|
| No source file over **500 lines**; split by responsibility before that (the largest is ~240) | Review (`wc -l`) |
| Keep it simple: no abstraction without a second use, no framework where a function will do | Review |
| Business rules live **only** in `backend/app/domain/`; the API, DB and UI never re-implement them | Layering (below), oracle tests |
| Every rule carries its id (`BR-xx`) in a comment or docstring, and its tests are named after it | Review, `docs/business-rules.md` |
| Configuration comes from environment variables with safe defaults; never hard-code settings or secrets | Review, `app/config.py` |
| All dependencies pinned to exact versions | `requirements*.txt`, `package-lock.json`, pip-audit / npm audit in CI |
| LF line endings in the repo | `.gitattributes` |

## 2. Python (backend)

**Style and tooling**
- Python 3.12, PEP 8, line length 120.
- Ruff lint rules: `E`, `F` (pyflakes), `I` (isort), `B` (bugbear), `UP` (pyupgrade), `SIM`. Run `ruff check app tests alembic`; CI fails on any finding.
- `from __future__ import annotations` in every module; type hints on every public function.
- Enums are `StrEnum`, so values serialise as their spec strings ("Data issue", "Critical").

**Structure (dependencies point inwards only)**

```
api  ──►  services  ──►  domain   (stdlib only)
             │
             └──►  db (SQLAlchemy)
```

- `domain/` imports nothing from `api`, `services` or `db`, and no third-party package.
- `api/routes.py` stays thin: validate, call one service, map to a Pydantic schema.
- `services/` own transactions and persistence; `domain/` is pure and deterministic, because "today" is `AS_OF_DATE`, never the clock.

**Domain code**
- Parsers return `(value, issue_code)` and never raise on bad data (NFR: the import never crashes on a bad row).
- Rule tables (points, thresholds) are module-level constants next to the function that uses them, so a rule change is one edit.
- Money and averages use `Decimal` with `ROUND_HALF_UP`, never `float` or `round()`.
- Dataclasses for domain types; Pydantic only at the HTTP edge.

**Errors and logging**
- Expected failures become HTTP errors with a clear `detail` (404, 413, 422). Unexpected ones are logged with a stack trace and return a generic 500.
- Use `logging.getLogger(__name__)`; never `print` in app code (the CLI's user output is the exception).
- Log events with `key=value` pairs: `import 3 stored agents=300 ...`.
- Never log secrets or full uploaded content.

**Docstrings and comments**
- Every module has a docstring saying what it is responsible for.
- Public functions have a one-line docstring; explain *why* when it isn't obvious (e.g. why the import endpoint is sync).
- Comments explain intent and judgement calls, not what the next line does.

**Database**
- The schema changes **only** through Alembic migrations in `backend/alembic/versions/`, numbered `0002_...`, `0003_...`.
- Generic SQLAlchemy types (`JSON`, `Numeric`) so the same schema runs on PostgreSQL and SQLite.
- Index every column used for filtering or sorting.

## 3. TypeScript / React (frontend)

- TypeScript `strict`, with `noUnusedLocals` and `noUnusedParameters`; `npm run build` type-checks first.
- Function components and hooks only. One page per file in `src/pages/`; shared pieces in `components.tsx`; pure helpers in `format.ts` (unit-tested).
- All HTTP calls go through `src/api.ts`, whose types mirror `backend/app/api/schemas.py`.
- The UI never recomputes a business rule; it shows what the API returns.
- Filters live in the URL query string, so views can be bookmarked and shared.
- Accessibility: interactive elements are real `<button>`/`<a>`/`<input>`; sortable headers expose `aria-sort`; every input has a label or placeholder.
- No UI or chart library: plain CSS in `styles.css`.

## 4. Tests

- Test names state the rule and the behaviour: `TestBR14Exemptions::test_exemption_does_not_change_active_or_data_issue`.
- One test class per business rule; edge cases from the spec are parametrised.
- API tests go through real Alembic migrations, on PostgreSQL in CI and in `scripts/test-backend.*`.
- A failing test is fixed in the code, never "fixed" by weakening the assertion. Each defect found gets a regression test (see the [test report](testing/test-report.md)).

## 5. Git

- Conventional Commits: `feat(api): ...`, `fix: ...`, `test: ...`, `docs: ...`, `chore: ...`.
- Small commits, one phase or one fix each; CI must be green before merging.
- Never commit `.env`, databases, `node_modules` or the original exercise bundle (see `.gitignore`).
