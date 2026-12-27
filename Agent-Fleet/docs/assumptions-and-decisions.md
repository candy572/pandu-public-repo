# Assumptions and decisions

← [Documentation hub](README.md) · [Project README](../README.md)

`BUILD_SPEC.md` §2: *"Where you think a rule is ambiguous, pick the most reasonable
reading, write it down … and keep going."* This page lists every ambiguity found.

Two kinds of entry:
- **Decided with the product owner (PO)**: asked explicitly on 2026-12-26. The answer is recorded.
- **Assumption**: a reading chosen by the developer and documented here.

Each entry is enforced by at least one test.

## Decisions taken with the product owner

| # | Question | Decision | Effect on the supplied data |
|---|---|---|---|
| D1 | BR-09: should `UNKNOWN_CONNECTOR` count once per unknown connector or once per agent? | **Per distinct unknown connector per agent.** A repeated name within one agent counts once | `issue_counts.UNKNOWN_CONNECTOR` = 7 |
| D2 | BR-14: an exemption for an unknown agent that is also expired. Which code? | **Expired only**: the date is checked before the agent. ⚠ Note: BR-14's wording ("Otherwise …") suggests the opposite order; the PO chose date first | None (EXM-012's date is valid). It can differ on a fresh data pack |
| D3 | An agent has one valid and one expired exemption. Is the expired row still counted? | **Yes, counted per row**, as §BR-23 says | `EXEMPTION_EXPIRED` = 3 (includes EXM-010) |
| D4 | A row with a blank `agent_id`? | **Reject and report.** Counted in `rows_in_file`, shown on the data quality page, not in the register | None in the supplied data |
| D5 | Decisions of agents that left the export on re-import? | **Delete them** (spec: kept "as long as the agent is still in the export") | Import response reports kept/dropped |
| D6 | Which agents can get a decision? | **Any agent in the register**, not only queue members | — |
| D7 | Can a decision be changed? | **Yes, append-only history.** The latest decision is current | — |
| D8 | Reviewer identity? | **Typed name**, remembered by the browser; no sign-in | — |
| D9 | Where do tests run? | **PostgreSQL via Docker** locally (`scripts/test-backend.*`) and in CI; SQLite only as a no-Docker fallback | — |
| D10 | Deployment target? | **Docker Compose on a single VM** | See [deploy guide](how-to/deploy.md) |
| D11 | BR-03: date-times with fractional seconds (`…:00.123Z`)? | **Accept them.** The fraction never changes the date | None in the supplied data |
| D12 | An employee with an unrecognised `employment_status` (e.g. "Contractor")? | **Owner Unknown**: `OWNER_NOT_FOUND`, orphaned, not reachable for notices | None in the supplied data |

## Developer assumptions

**Import and cleaning**
- A1. `rows_in_file` counts data rows (header excluded), including duplicates and rejected rows.
- A2. CSV headers are trimmed and case-insensitive; a UTF-8 BOM is tolerated; extra columns are ignored; blank lines are skipped. A missing required column, or a file that isn't UTF-8, rejects the whole import (422) and changes nothing.
- A3. `exported_at` is compared as a UTC instant, not as text. An unreadable value sorts as the oldest export.
- A4. A date-time with a space instead of `T` is invalid. So is one with fractional *minutes* (`10:00.5`).
- A5. The future-date check (BR-04) runs on the UTC date **after** conversion.
- A6. Every issue code is counted per occurrence in `issue_counts` (an agent can contribute several).
- A7. A connector-catalog tier other than Low/Medium/High counts as High.
- A8. `environment` is stored as given; the spec says it is clean.

**Ownership and notices**
- A9. Employment status is matched case-insensitively.
- A10. For a terminated owner, the owner contact is the owner's manager (if reachable) and the manager contact is *that* manager's manager (if reachable).
- A11. Only Notify, Warn, Disable and Retire produce notices; Exempt, Active and Data issue produce none.

**Exemptions**
- A12. `expires_on` accepts the BR-03 formats. A future date is expected and valid (BR-04 applies only to agent fields). A blank `agent_id` counts as an unknown agent.

**Reporting and UI**
- A13. `average_risk_score` covers every agent, including Data issue agents.
- A14. A per-agent monthly cost is shown, rounded half up to 2 dp.
- A15. The dashboard's total dollars come from `GET /api/dashboard`, because §8 forbids extra keys in `/api/summary`.
- A16. Recipients are returned as a JSON list by the API and joined with `;` in the UI and the CSV export.
- A17. Every import needs all four files, because the rules cross-reference them.
- A18. The search box matches id, name, owner email and description; `%` and `_` are literal characters.
