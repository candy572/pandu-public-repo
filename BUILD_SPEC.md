# Take-home exercise: AI Agent Fleet Register ("Fleetwatch")

**Role:** Senior Full Stack Developer
**Suggested effort:** about 4 focused hours, using whatever AI coding tools you normally use
**Deliverable:** a GitHub repository (public, or private with access for the reviewer we name)

---

## 1. Background

Kestrel Ridge Solutions is a fictional IT services company with about 4,000 staff. Over the last 18 months its employees have built roughly 300 AI agents on a low-code agent platform. Some agents are busy and well run. Others were built for a pilot and forgotten, belong to people who have left, or connect to sensitive systems with no sign-in.

The AI governance team can export the agent inventory from the platform as CSV, and HR can export the staff directory. Today they review the export by hand in a spreadsheet. They want a small internal web application, **Fleetwatch**, that:

1. imports the exports,
2. cleans them by a fixed set of rules,
3. scores every agent for risk,
4. works out where each agent sits on the inactivity ladder (notify, warn, disable, retire),
5. builds a prioritised review queue that reviewers can work through and record decisions on, and
6. shows the state of the fleet on a dashboard.

All people, agents and data in this pack are made up.

## 2. What we are testing

We want to see how you turn written business rules into working, tested software, and how you handle messy real-world data. The rules in section 6 are deliberately exact: **two correct builds should produce the same numbers.** Where you think a rule is ambiguous, pick the most reasonable reading, write it down in your README under "Assumptions", and keep going.

Use AI tools as much as you like. We care that you understand, review and can explain everything you submit.

## 3. User stories

| ID | As a... | I want to... | So that... |
|---|---|---|---|
| US-1 | governance analyst | upload the four CSV files and see what was imported, cleaned or rejected | I trust the numbers |
| US-2 | governance analyst | see every agent with its owner status, stage, risk score and issues | I have one register of the fleet |
| US-3 | governance analyst | filter and search the register (stage, risk band, owner status, environment, free text) | I can find the agents I care about |
| US-4 | reviewer | open an agent and see why it scored what it scored, point by point | I can defend a decision |
| US-5 | reviewer | work through a review queue in a fixed priority order and record Keep, Disable or Retire with a note | the backlog goes down and there is an audit trail |
| US-6 | governance lead | see a dashboard of stage counts, risk bands, orphaned agents and reclaimable credits | I can report on the fleet |
| US-7 | governance analyst | see who would be notified for each agent on the inactivity ladder | the notices go to the right people |
| US-8 | governance analyst | download the cleaned register as CSV | I can share it |

## 4. Required features

**Must have**

1. **Import.** Upload `agents.csv`, `employees.csv`, `connectors.csv` and `exemptions.csv` (one request or four, your choice). Re-importing replaces the register data but keeps reviewer decisions (BR-21).
2. **Persistence in PostgreSQL**, with a schema created by migrations (not by hand).
3. **REST API** (Python: FastAPI, Django or Flask). At minimum, these or clear equivalents:
   - `POST /api/imports` uploads the files and returns counts
   - `GET /api/agents` lists agents with filters, search, sorting and paging
   - `GET /api/agents/{agent_id}` returns one agent with its score breakdown, issues and notice recipients
   - `GET /api/review-queue` returns the ordered queue
   - `POST /api/agents/{agent_id}/decision` records a reviewer decision
   - `GET /api/summary` returns the summary JSON in section 8 exactly
   - `GET /api/exports/register.csv` downloads the cleaned register
4. **Web UI** (JavaScript or TypeScript with a modern framework such as React or Vue): dashboard, register table, agent detail, review queue with decision actions, and a data quality page.
5. **Automated tests** that cover the business rules, including the edge cases called out in section 6.
6. **Runs with one command**, for example `docker compose up`, from a clean clone.
7. **CI**: a GitHub Actions workflow that runs your tests on every push.
8. **`results/summary.json`** committed to the repo: the output of `GET /api/summary` after importing the supplied data with no reviewer decisions.

**Nice to have (only if you have time; not expected)**

- Dependency or container image vulnerability scanning in CI (for example pip-audit, npm audit or Trivy)
- Kubernetes manifests or a Helm chart
- Simple sign-in or reviewer identity
- Charts on the dashboard
- An audit history view per agent

## 5. The data pack

All files are UTF-8 CSV with a header row, in `data/`. An Excel copy of the same data is in `data/agent_fleet_data_pack.xlsx` for convenience; the CSVs are the source of truth. **The data contains deliberate problems.** Section 6 says how to treat each one. Do not fix the files by hand: your import must handle them.

### 5.1 `agents.csv` (311 rows)

| Column | Meaning | Notes |
|---|---|---|
| `agent_id` | Platform ID, e.g. `AGT-0042` | Case and surrounding spaces vary. The same agent can appear more than once. |
| `agent_name` | Display name | |
| `description` | What the agent does | May be blank |
| `owner_email` | Owner's work email | Case and spaces vary. May be blank or not in the directory. |
| `environment` | `Production`, `Test` or `Development` | Clean |
| `created_date` | Date the agent was created | See BR-03 for formats |
| `last_modified_date` | Date the agent was last edited | See BR-03 |
| `last_used_date` | Date of the last conversation | Blank means never used |
| `sensitivity_label` | Highest data label the agent can reach | See BR-06 |
| `external_sharing` | Can people outside the company use it? | See BR-05 |
| `authentication` | How users sign in to the agent | See BR-07 |
| `write_actions` | Can it create, change or delete records in connected systems? | See BR-05 |
| `data_sources` | Connectors it uses, separated by `;` | See BR-09 |
| `allocated_credits` | Monthly platform credits reserved for the agent | See BR-08 |
| `exported_at` | When this row was exported (ISO 8601, UTC) | Always valid. Used for duplicates. |

### 5.2 `employees.csv` (150 rows)

| Column | Meaning |
|---|---|
| `employee_email` | Work email (clean, lower case) |
| `full_name` | Name |
| `department` | Department |
| `manager_email` | The person's manager (blank for the two executives) |
| `employment_status` | `Active`, `On Leave` or `Terminated` |
| `termination_date` | Set when terminated |

### 5.3 `connectors.csv` (17 rows)

`connector_name`, `risk_tier` (`Low`, `Medium`, `High`), `category`. This is the approved connector catalog.

### 5.4 `exemptions.csv` (13 rows)

`exemption_id`, `agent_id`, `reason`, `approved_by`, `expires_on`. An exemption stops an agent moving down the inactivity ladder while it is valid (BR-14).

## 6. Business rules

**Configuration.** Treat these as settings, not hard-coded literals:

| Setting | Value |
|---|---|
| `AS_OF_DATE` | `2026-12-15` (all "today" calculations use this date, never the system clock) |
| `CREDIT_PRICE_USD` | `0.01` per credit |
| `GOVERNANCE_MAILBOX` | `ai-governance@kestrelridge.example` |

Rules apply **after** duplicates are removed (BR-02). Problems found in a row that was discarded as a duplicate are not reported.

### Import and cleaning

**BR-01 Normalising identifiers.** Trim spaces from every value. Upper-case `agent_id` (so ` agt-0042` becomes `AGT-0042`). Lower-case all email addresses. Compare connector names case-insensitively.

**BR-02 Duplicates.** Rows with the same normalised `agent_id` are one agent. Keep the row with the latest `exported_at`. If two rows have the same `exported_at`, keep the one that appears later in the file. Report the number of rows removed as `duplicate_rows_removed`. Note that the row that appears later in the file does not always win.

**BR-03 Date formats.** A date field is valid if it is either:
- `YYYY-MM-DD` and a real calendar date, or
- an ISO 8601 date-time `YYYY-MM-DDTHH:MM` or `YYYY-MM-DDTHH:MM:SS`, optionally followed by `Z` or an offset such as `-05:00`. Convert it to UTC and keep the UTC calendar date. A date-time with no offset is UTC.

Example: `2026-11-15T21:30:00-05:00` is `2026-11-16T02:30:00Z`, so the date is **2026-11-16**.

Anything else (for example `11/15/2026`, `15-Nov-2026`, `2026/11/15`, `31/02/2026`, `unknown`) is invalid: treat the field as blank and log `INVALID_DATE:<field name>`. A blank field is not an issue in itself.

**BR-04 Future dates.** A valid date later than `AS_OF_DATE` is treated as blank and logged as `FUTURE_DATE:<field name>`.

**BR-05 Yes/no fields** (`external_sharing`, `write_actions`). Case-insensitive `Y`, `YES`, `TRUE`, `1` mean yes; `N`, `NO`, `FALSE`, `0` mean no. Anything else, including blank, is logged as `INVALID_BOOLEAN:<field name>` and treated as **yes** (assume the riskier value).

**BR-06 Sensitivity label.** Normalise by trimming, lower-casing, turning `-` and `_` into spaces and collapsing repeated spaces. The result must be one of `public`, `internal`, `confidential`, `highly confidential` (so `Highly-Confidential` and ` CONFIDENTIAL ` are valid). Anything else, including blank, is logged as `INVALID_SENSITIVITY` and treated as **Highly Confidential**.

**BR-07 Authentication.** Normalise as in BR-06. Valid values are `sso`, `service account` and `none`. Anything else, including blank, is logged as `INVALID_AUTHENTICATION` and treated as **none**.

**BR-08 Allocated credits.** Must be a whole number written with digits only (no sign, decimal point or thousands separator). `1,200`, `-50`, `750.5`, `n/a` and blank are invalid: log `INVALID_CREDITS` and use 0.

**BR-09 Connectors.** Split `data_sources` on `;`, trim each part, drop empty parts, and drop repeats (case-insensitive). Match each to `connectors.csv` case-insensitively. A connector that is not in the catalog is logged as `UNKNOWN_CONNECTOR` (once per unknown connector) and counts as **High** risk.

### Ownership

**BR-10 Owner status.**
- `Active`: the owner is in the directory with status Active or On Leave.
- `Terminated`: the owner is in the directory with status Terminated. Log `OWNER_TERMINATED`.
- `Unknown`: the owner email is blank (log `OWNER_MISSING`) or not in the directory (log `OWNER_NOT_FOUND`).

An agent is **orphaned** when its owner status is Terminated or Unknown.

### Inactivity ladder

**BR-11 Last activity date** is the later of `last_used_date` and `last_modified_date` (using only valid values). If both are blank, use `created_date`. If that is also blank, the agent cannot be placed on the ladder: log `NO_USABLE_DATES` and set its stage to `Data issue`.

**BR-12 Days inactive** = `AS_OF_DATE` minus last activity date, in whole days. Same day is 0.

**BR-13 Stage** from days inactive:

| Days inactive | Stage |
|---|---|
| 0 to 29 | `Active` |
| 30 to 33 | `Notify` |
| 34 to 36 | `Warn` |
| 37 to 89 | `Disable` |
| 90 or more | `Retire` |

Example: last used 2026-11-10, last modified 2026-11-20. Last activity is 2026-11-20, which is 25 days before 2026-12-15, so the stage is `Active`.

**BR-14 Exemptions.**
- Normalise `agent_id` as in BR-01.
- An exemption for an agent that is not in the register is counted as `EXEMPTION_UNKNOWN_AGENT` and ignored.
- Otherwise, an exemption whose `expires_on` is before `AS_OF_DATE`, or blank or invalid, is counted as `EXEMPTION_EXPIRED` and ignored. An exemption that expires **on** `AS_OF_DATE` is still valid.
- If an agent has more than one valid exemption, use the latest `expires_on`.
- A valid exemption changes stage `Notify`, `Warn`, `Disable` or `Retire` to `Exempt`. It does not change `Active` or `Data issue`.

### Risk score

**BR-15 Risk points.** Add up:

| Factor | Points |
|---|---|
| Sensitivity: Public / Internal / Confidential / Highly Confidential | 0 / 10 / 25 / 40 |
| External sharing is yes | 20 |
| Authentication: SSO / Service account / None | 0 / 5 / 15 |
| Write actions is yes | 10 |
| Highest connector risk tier: none or Low / Medium / High | 0 / 5 / 10 |
| Agent is orphaned | 15 |
| Description is blank | 5 |

**BR-16 Score and band.** The score is the total, capped at 100. Bands: `Low` 0 to 24, `Medium` 25 to 49, `High` 50 to 74, `Critical` 75 to 100.

Example: Confidential (25) + external sharing (20) + SSO (0) + no write actions (0) + connectors Salesforce (High) and Teams (Low) (10) + active owner (0) + has a description (0) = **55, High**.

**BR-17 Explainability.** Store and show the points for each factor, not just the total.

### Notices

**BR-18 Notice recipients.** Only agents at stage `Notify`, `Warn`, `Disable` or `Retire` get notices. A person counts as *reachable* if they are in the directory with status Active or On Leave.
- **Owner contact:** the owner if the owner status is Active. If the owner is Terminated, the owner's manager (from the terminated person's directory row) if reachable. If the owner is Unknown, nobody.
- **Manager contact:** the manager of the owner contact, if reachable. Nobody if there is no owner contact.
- `Notify` goes to the owner contact. `Warn` goes to the owner contact and manager contact. `Disable` and `Retire` go to the owner contact, manager contact and `GOVERNANCE_MAILBOX`.
- Drop anyone who is "nobody". If no one is left, send to `GOVERNANCE_MAILBOX`.
- Output recipients lower case, without repeats, sorted A to Z, joined with `;`.

### Review queue

**BR-19 Who is in the queue.** An agent is in the review queue if any of these is true: risk band is High or Critical; it is orphaned; its stage is `Disable`, `Retire` or `Data issue`. Exempt agents still enter the queue if they are High, Critical or orphaned. Record which reasons applied.

**BR-20 Queue order.** Sort by risk band (Critical, High, Medium, Low), then risk score (highest first), then days inactive (highest first; agents with no days inactive go last), then `agent_id` (A to Z).

**BR-21 Reviewer decisions.** A reviewer can record `Keep`, `Disable` or `Retire` with their name and a timestamp. `Keep` needs a note of at least 10 characters. An agent with a decision leaves the open queue. Decisions are kept when data is re-imported, as long as the agent is still in the export. Decisions do not change the summary figures in section 8, which describe the imported data.

### Money and reporting

**BR-22 Credits and cost.** Monthly cost = allocated credits × `CREDIT_PRICE_USD`. **Reclaimable credits** = total allocated credits of agents at stage `Disable` or `Retire` (exempt agents are not included). Money values are rounded half up to 2 decimal places.

**BR-23 Issue log.** Keep every issue code from these rules against the agent it belongs to, and show them on the agent detail page and the data quality page. Codes: `INVALID_DATE:<field>`, `FUTURE_DATE:<field>`, `INVALID_BOOLEAN:<field>`, `INVALID_SENSITIVITY`, `INVALID_AUTHENTICATION`, `INVALID_CREDITS`, `UNKNOWN_CONNECTOR`, `OWNER_MISSING`, `OWNER_NOT_FOUND`, `OWNER_TERMINATED`, `NO_USABLE_DATES`. Exemption problems (`EXEMPTION_UNKNOWN_AGENT`, `EXEMPTION_EXPIRED`) are counted per exemption row.

**BR-24 Averages.** `average_risk_score` is the mean score across all agents in the register, rounded half up to 2 decimal places.

## 7. Screens

You decide the design. We expect at least:

- **Dashboard:** agents in the register, counts by stage, counts by risk band, orphaned agents, review queue size, total and reclaimable credits (and dollars).
- **Register:** sortable, filterable, searchable table; one row per agent.
- **Agent detail:** all cleaned fields, the score breakdown (BR-17), issues, stage, exemption, notice recipients, decision history.
- **Review queue:** in BR-20 order, with Keep, Disable and Retire actions.
- **Data quality:** rows read, duplicates removed, counts per issue code, exemption problems.

## 8. Required output: `GET /api/summary` and `results/summary.json`

Return exactly these keys. Counts are integers. Every key in `stage_counts`, `risk_band_counts` and `notifications_by_stage` must be present even when the count is 0. `issue_counts` lists only codes that occur, keyed by the exact code (for example `INVALID_DATE:created_date`), sorted A to Z.

```json
{
  "as_of_date": "2026-12-15",
  "rows_in_file": 0,
  "duplicate_rows_removed": 0,
  "agents_in_register": 0,
  "stage_counts": {"Active": 0, "Notify": 0, "Warn": 0, "Disable": 0, "Retire": 0, "Exempt": 0, "Data issue": 0},
  "risk_band_counts": {"Low": 0, "Medium": 0, "High": 0, "Critical": 0},
  "average_risk_score": 0.0,
  "orphaned_agents": 0,
  "review_queue_size": 0,
  "review_queue_top_10": ["AGT-0000"],
  "notifications_by_stage": {"Notify": 0, "Warn": 0, "Disable": 0, "Retire": 0},
  "notifications_to_governance_mailbox": 0,
  "total_allocated_credits": 0,
  "reclaimable_credits": 0,
  "reclaimable_usd": 0.0,
  "issue_counts": {"CODE": 0},
  "exemption_issue_counts": {"EXEMPTION_UNKNOWN_AGENT": 0, "EXEMPTION_EXPIRED": 0},
  "valid_exemptions": 0
}
```

Definitions: `review_queue_size` counts agents that meet BR-19, whether or not they have a decision. `notifications_by_stage` counts agents that get a notice, by stage. `notifications_to_governance_mailbox` counts agents whose recipients include the governance mailbox. `valid_exemptions` counts agents with at least one valid exemption (whatever their stage).

## 9. Non-functional expectations

- Python backend, PostgreSQL, JavaScript or TypeScript front end. Pick the frameworks you are fastest with.
- Business rules live in one testable place, not spread across the UI and SQL. Rule IDs (BR-xx) appear in code comments or test names so we can trace them.
- Importing the supplied files takes a few seconds, not minutes.
- The import never crashes on a bad row. Bad values are handled by the rules and logged.
- No secrets in the repo. Configuration comes from environment variables with sensible defaults.
- Dependencies are pinned.

## 10. What to submit

Send us the repository link. The repo must include:

1. Source code for the API, the UI and the database migrations.
2. `README.md` with: how to run it (one command), how to run the tests, your architecture in a few lines, and an **Assumptions** section.
3. `AI_USAGE.md`: which AI tools you used, for what, and how you checked their output. Be honest; using AI heavily is fine.
4. Tests, and the CI workflow file.
5. `results/summary.json` (section 8).
6. Optionally, a short screen recording or screenshots.

We may run your app against a fresh data pack in the same format during the follow-up interview, so please compute everything from the files rather than hard-coding any figures.

## 11. How your submission is evaluated

| Area | Weight |
|---|---|
| Correct results against our own calculation | 30% |
| Business rules implemented clearly, with tests for the edge cases | 20% |
| Backend and data design (schema, migrations, API) | 15% |
| Front end usability | 10% |
| Runs with one command; CI; security hygiene | 10% |
| README, assumptions and AI usage notes | 10% |
| Judgement: sensible handling of anything the spec does not cover | 5% |

In the follow-up interview we will ask you to walk us through your code and change one rule live.
