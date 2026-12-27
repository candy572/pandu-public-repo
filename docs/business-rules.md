# Business rule traceability

← [Documentation hub](README.md) · [Project README](../README.md)

Every rule in `BUILD_SPEC.md` section 6, where it is implemented and where it
is tested. Search the code for the rule id (e.g. `BR-14`) to find it.

| Rule | Implementation | Tests |
|---|---|---|
| BR-01 Normalising identifiers | `domain/cleaning.py` `clean_text`, `normalise_agent_id`, `normalise_email` | `test_cleaning.py::TestBR01Normalising` |
| BR-02 Duplicates | `domain/dedupe.py` `deduplicate` | `test_dedupe_and_ladder.py::TestBR02Duplicates`, golden test |
| BR-03 Date formats | `domain/cleaning.py` `parse_iso_date`, `parse_date_field` | `TestBR03Dates` |
| BR-04 Future dates | `domain/cleaning.py` `parse_date_field` | `TestBR04FutureDates` |
| BR-05 Yes/no fields | `domain/cleaning.py` `parse_bool` | `TestBR05Booleans` |
| BR-06 Sensitivity | `domain/cleaning.py` `parse_sensitivity` | `TestBR06Sensitivity` |
| BR-07 Authentication | `domain/cleaning.py` `parse_authentication` | `TestBR07Authentication` |
| BR-08 Credits | `domain/cleaning.py` `parse_credits` | `TestBR08Credits` |
| BR-09 Connectors | `domain/cleaning.py` `parse_connectors`, `highest_tier`; `csv_io.build_catalog` | `TestBR09Connectors` |
| BR-10 Owner status | `domain/people.py` `owner_status`, `is_orphaned` | `test_people_scoring.py::TestBR10Owner` |
| BR-11 Last activity | `domain/ladder.py` `last_activity_date` | `TestBR11LastActivity` |
| BR-12 Days inactive | `domain/ladder.py` `days_inactive` | `TestBR12BR13Stages` |
| BR-13 Stage | `domain/ladder.py` `STAGE_THRESHOLDS`, `stage_for` | `TestBR12BR13Stages` (every boundary) |
| BR-14 Exemptions | `domain/ladder.py` `check_exemptions`, `best_exemptions`, `apply_exemption` | `TestBR14Exemptions` |
| BR-15 Risk points | `domain/scoring.py` point tables, `score_breakdown` | `TestBR15BR16Scoring` (spec example = 55) |
| BR-16 Score and band | `domain/scoring.py` `risk_score`, `risk_band` | `test_score_capped_at_100`, `test_band_boundaries` |
| BR-17 Explainability | `score_breakdown` stored in `agents.score_breakdown`, shown on agent detail | `test_breakdown_lists_every_factor` |
| BR-18 Notice recipients | `domain/people.py` `owner_contact`, `notice_recipients` | `TestBR18Notices` |
| BR-19 Queue membership | `domain/scoring.py` `queue_reasons` | `TestBR19BR20Queue` |
| BR-20 Queue order | `domain/scoring.py` `queue_sort_key`, `rank_queue` | `test_order`, `test_review_queue_order_matches_summary` |
| BR-21 Decisions | `services/register_service.py` `record_decision`; `services/import_service.py` `_replace_register` | `test_api.py::test_decision_rules_and_queue_effect`, `test_reimport_keeps_decisions_for_agents_still_exported` |
| BR-22 Credits and cost | `domain/summary.py` `monthly_cost`, `round_money` | golden test (`reclaimable_usd`) |
| BR-23 Issue log | issues collected in `cleaning.clean_agent_row` and `pipeline.evaluate_agent`; `summary.issue_counts` | `test_clean_row_collects_every_issue`, golden test |
| BR-24 Averages | `domain/summary.py` `build_summary` | golden test (`average_risk_score`) |

## Changing a rule live (interview task)

1. Find the rule id in this table, open the file, change the constant or function.
2. Update or add the matching test, then run `pytest`.
3. Regenerate the summary: `python -m app.cli summary ../data --out ../results/summary.json`.
4. The golden test (`test_committed_summary_matches_engine`) confirms the two agree.

Example: making Notify start at 28 days is a one-line edit to
`STAGE_THRESHOLDS` in `ladder.py` plus the boundary cases in `TestBR12BR13Stages`.
