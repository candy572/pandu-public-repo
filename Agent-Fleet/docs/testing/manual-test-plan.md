# Manual test plan

← [Documentation hub](../README.md) · [Project README](../../README.md)

Run this on a disposable stack before a release: `docker compose down -v && docker compose up -d --build --wait`, then open http://localhost:8080. "Expected" values are for the supplied data pack with `AS_OF_DATE=2026-12-15`.

Each case lists its spec reference and the automated test that covers it (if any).

## US-1 Import (§4.1, BR-01..09, BR-21)

| # | Steps | Expected | Auto |
|---|---|---|---|
| M1.1 | Import page: choose the four files from `data/`, then Import | "done". Rows 311, duplicates removed 11, agents 300, rejected 0 | `test_import_screen_uploads_four_files` |
| M1.2 | Upload with one file missing (curl without `exemptions`) | 422, register unchanged | `test_import_missing_file_is_422` |
| M1.3 | Upload an `employees.csv` saved as Latin-1 | 422 "employees.csv is not valid UTF-8". Dashboard still shows 300 | `test_import_non_utf8_is_422_and_changes_nothing` |
| M1.4 | Rename a header (e.g. `agent_id` to `id`) and upload | 422 "agents.csv is missing columns: agent_id" | `test_api.py` |
| M1.5 | Upload an `agents.csv` with only the header row | 201, 0 agents. Dashboard all zeros, average 0.0 | `test_header_only_agents_file_gives_empty_register` |
| M1.6 | Record a decision, then re-import the same files | Decision still on the agent; response `decisions_kept` ≥ 1 | `test_reimport_keeps_decisions_for_agents_still_exported` |
| M1.7 | Re-import with that agent's rows removed from `agents.csv` | `decisions_dropped` = 1; the decision is gone (D5) | `test_api.py` |
| M1.8 | Start two uploads at the same moment | Both 201; register consistent (300) | `test_concurrent_imports_do_not_collide` |

## US-2 / US-3 Register (§7)

| # | Steps | Expected | Auto |
|---|---|---|---|
| M2.1 | Open Register | "300 agents match.", 12 pages of 25 | `test_register_filter_search_sort_page` |
| M2.2 | Stage = Retire | 58. Each other stage matches the dashboard count | `test_register_filters_combine_and_counts_match_summary` |
| M2.3 | Risk band High + Environment Production | Only rows with both | same |
| M2.4 | Owner status Terminated, then Unknown | Totals add up to 33 (orphaned) | same |
| M2.5 | Search `AGT-0092`, `agt-0092`, part of an owner email in capitals | Finds it (case-insensitive) | `test_search_is_case_insensitive…` |
| M2.6 | Search `%` and `_` | 0 results, because wildcards are literal (defect F6, fixed) | same |
| M2.7 | Click Risk twice | Descending, first row 100. The header shows ▼ and `aria-sort=descending` | E2E |
| M2.8 | Sort by Days inactive, both ways | Blank (Data issue) rows last in both directions | `test_sorting_both_directions_with_nulls_last` |
| M2.9 | Tab to a column header and press Enter | Sorts (keyboard accessible, defect F7, fixed) | E2E (role=button) |
| M2.10 | Edit the URL to `?stage=Bogus` | 422 error shown, no silent empty table (F4) | `test_register_rejects_invalid_query_values` |
| M2.11 | Copy the URL of a filtered view into a new tab | Same view (filters live in the URL) | — |

## US-4 / US-7 Agent detail (§7, BR-16..18)

| # | Steps | Expected | Auto |
|---|---|---|---|
| M4.1 | Open AGT-0092 | Stage Data issue; issues `INVALID_DATE:created_date`, `INVALID_DATE:last_modified_date`, `NO_USABLE_DATES`; the breakdown sums to the score | E2E + `test_every_agent_detail_is_explainable…` |
| M4.2 | Open any Retire agent | Recipients include `ai-governance@kestrelridge.example`, joined with `;` | `test_notice_recipients_shown_for_ladder_stage` |
| M4.3 | Open an Active or Exempt agent | "No notice at stage …" | API test |
| M4.4 | Open AGT-0021 | Exemption EXM-001 used; the exemptions table shows VALID and EXEMPTION_EXPIRED | `test_agent_with_valid_and_expired_exemption` |
| M4.5 | Open `/agents/AGT-9999` | "Agent AGT-9999 not found" | API test |

## US-5 Review queue (BR-19..21)

| # | Steps | Expected | Auto |
|---|---|---|---|
| M5.1 | Open Review queue | 188 open items; the first 10 equal the dashboard's top 10 | `test_queue_membership_and_full_order` |
| M5.2 | Check the order across a band boundary | Critical before High before Medium/Low; ties broken by score, then days, then id | same |
| M5.3 | Keep with note "too short" | "Keep needs a note of at least 10 characters." Nothing saved | E2E + `test_decision_validation` |
| M5.4 | Keep with a blank reviewer | Rejected | `test_decision_validation` |
| M5.5 | Retire the top item | The row disappears; the dashboard numbers **do not change** (BR-21) | E2E + acceptance run |
| M5.6 | Tick "Show agents that already have a decision" | The decided agent is back, showing its decision | E2E |
| M5.7 | Decide the same agent twice | The latest decision is current; both are in the history (D7) | `test_latest_decision_wins_and_history_is_kept` |

## US-6 Dashboard (§7, §8)

| # | Steps | Expected | Auto |
|---|---|---|---|
| M6.1 | Open Dashboard | 300 agents; orphaned 33; queue 188; average 38.97; credits 425,600 ($4,256.00); reclaimable 169,350 ($1,693.50) | `test_dashboard_shows_section_7_figures` |
| M6.2 | Stage and band bars | Match `results/summary.json` | E2E |
| M6.3 | Click a top-10 id | Opens that agent | — |

## US-8 Export and data quality

| # | Steps | Expected | Auto |
|---|---|---|---|
| M8.1 | Register, then Download CSV | `register.csv` with 300 data rows | `test_csv_download_link`, `test_export_has_one_row…` |
| M8.2 | Open in Excel an export where an agent name starts with `=` | Shown as text, not run as a formula | `…blocks_formula_injection` |
| M8.3 | Data quality page | Rows 311, duplicates 11, issue counts, 13 exemptions with status | `test_data_quality_screen` |

## Non-functional (§9)

| # | Check | Expected |
|---|---|---|
| N1 | Import time | < 5 s (measured 0.09–0.18 s) |
| N2 | `docker compose up` from a fresh clone | Works with no `.env` and no manual steps |
| N3 | `git grep -i password` | Only defaults and documented placeholders |
| N4 | API container user | Not root (`docker compose exec api id -u` is not 0) |
| N5 | Response headers | `X-Request-ID`; nginx adds `X-Content-Type-Options: nosniff` |
| N6 | A fresh data pack (§10) | Numbers computed from the files. Nothing is hard-coded (oracle on 300 random packs) |
