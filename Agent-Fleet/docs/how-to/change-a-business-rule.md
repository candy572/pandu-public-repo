# How to change a business rule

← [Documentation hub](../README.md) · [Project README](../../README.md)

Every rule lives in one place under `backend/app/domain/`. A rule change is: **edit one constant or function, update its tests, re-import.**

## Where each rule lives

| Rule | File | Symbol |
|---|---|---|
| BR-02 dedupe | `dedupe.py` | `deduplicate` |
| BR-03..09 cleaning | `cleaning.py` | `parse_*`, `clean_agent_row` |
| BR-10 owner status, BR-18 recipients | `people.py` | `owner_status`, `notice_recipients` |
| BR-11/12 last activity, days | `ladder.py` | `last_activity_date`, `days_inactive` |
| BR-13 ladder thresholds | `ladder.py` | `STAGE_THRESHOLDS` |
| BR-14 exemptions | `ladder.py` | `check_exemptions`, `apply_exemption` |
| BR-16 points | `scoring.py` | `SENSITIVITY_POINTS`, `AUTH_POINTS`, `CONNECTOR_POINTS`, `*_POINTS` |
| BR-17 bands | `scoring.py` | `BAND_THRESHOLDS` |
| BR-19/20 queue | `scoring.py` | `queue_reasons`, `queue_sort_key` |
| BR-22..24 summary | `summary.py` | `build_summary` |
| As-of date, price, mailbox | `.env` | `AS_OF_DATE`, `CREDIT_PRICE_USD`, `GOVERNANCE_MAILBOX` (no code change) |

## Worked example: "Retire after 120 days instead of 90"

1. **Change the rule.** In `backend/app/domain/ladder.py`:

   ```python
   STAGE_THRESHOLDS: tuple[tuple[int, Stage], ...] = (
       (120, Stage.RETIRE),   # was 90
       (37, Stage.DISABLE),
       (34, Stage.WARN),
       (30, Stage.NOTIFY),
       (0, Stage.ACTIVE),
   )
   ```

2. **Update the oracle.** `backend/tests/spec_oracle.py` is an independent re-implementation of the spec, so make the same change there. Write it from the spec text, not by copying the engine.

3. **Run the tests.** `pytest -k "BR12BR13 or oracle"`. The BR-13 boundary tests fail and show exactly which expectations to update (89/90/91 days, now 119/120/121).

4. **Regenerate the expected output.** Run `python -m app.cli summary ../data --out ../results/summary.json`, then `git diff results/summary.json`. Read the diff: Retire should go down and Disable go up. Then update the numbers in `test_pipeline_golden.py`.

5. **Run everything**: `./scripts/test-backend.sh`.

6. **Apply it live.** Rebuild the API (`docker compose up -d --build api`), then re-import. The UI needs no change, because it only shows what the API computes.

7. **Record it.** Update `docs/business-rules.md` and, if the spec changed, the README's assumptions.

## Rules for rule changes

- Never compute a rule in the API, the SQL or the UI. If the UI needs a new number, add it to the domain result.
- One behaviour change per commit, with the BR id in the message: `feat(BR-11): retire after 120 days`.
- A new issue code appears on the Data quality page automatically (it lists whatever `issue_counts` contains). Document it in `docs/business-rules.md`.
