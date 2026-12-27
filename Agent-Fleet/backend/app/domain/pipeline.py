"""Orchestrates every business rule in spec order.

``run_pipeline`` is the one entry point used by the API import, the CLI and
the golden test. Rules apply *after* duplicates are removed (section 6), so
problems in discarded duplicate rows are never reported.
"""

from __future__ import annotations

import logging

from app.domain import ladder, people, scoring
from app.domain.cleaning import clean_agent_row, normalise_agent_id
from app.domain.csv_io import build_catalog, build_directory, read_csv
from app.domain.dedupe import deduplicate
from app.domain.models import AgentResult, CleanAgent, ExemptionCheck, PipelineResult, RuleSettings
from app.domain.summary import build_summary

logger = logging.getLogger(__name__)


def evaluate_agent(
    agent: CleanAgent,
    directory: people.Directory,
    exemption: ExemptionCheck | None,
    settings: RuleSettings,
) -> AgentResult:
    """Apply BR-10..BR-19 to one cleaned agent."""
    status, owner_issue = people.owner_status(agent.owner_email, directory)  # BR-10
    if owner_issue:
        agent.issues.append(owner_issue)
    orphaned = people.is_orphaned(status)

    last_activity, date_issue = ladder.last_activity_date(agent)  # BR-11
    if date_issue:
        agent.issues.append(date_issue)
    days = ladder.days_inactive(last_activity, settings.as_of_date)  # BR-12
    stage = ladder.apply_exemption(ladder.stage_for(days), exemption)  # BR-13, BR-14

    breakdown = scoring.score_breakdown(agent, orphaned)  # BR-15, BR-17
    score = scoring.risk_score(breakdown)  # BR-16
    band = scoring.risk_band(score)

    owner = directory.get(agent.owner_email)
    return AgentResult(
        agent=agent,
        owner_status=status,
        owner_name=owner.full_name if owner else "",
        owner_department=owner.department if owner else "",
        orphaned=orphaned,
        last_activity_date=last_activity,
        days_inactive=days,
        stage=stage,
        exemption=exemption,
        score_breakdown=breakdown,
        risk_score=score,
        risk_band=band,
        notice_recipients=people.notice_recipients(  # BR-18
            stage, agent.owner_email, status, directory, settings.governance_mailbox
        ),
        queue_reasons=scoring.queue_reasons(band, orphaned, stage),  # BR-19
    )


def run_pipeline(
    agents_rows: list[dict[str, str]],
    employees_rows: list[dict[str, str]],
    connectors_rows: list[dict[str, str]],
    exemptions_rows: list[dict[str, str]],
    settings: RuleSettings,
) -> PipelineResult:
    """Run all rules over already-parsed CSV rows."""
    rows_in_file = len(agents_rows)
    # Judgement call: a row with a blank agent_id cannot be an agent. It is
    # rejected (shown on the data quality page) instead of crashing.
    rejected = [
        {"row_number": str(index + 2), "reason": "BLANK_AGENT_ID"}
        for index, row in enumerate(agents_rows)
        if not normalise_agent_id(row.get("agent_id"))
    ]
    usable = [row for row in agents_rows if normalise_agent_id(row.get("agent_id"))]
    kept, duplicates = deduplicate(usable)  # BR-02

    directory = build_directory(employees_rows)
    catalog = build_catalog(connectors_rows)
    cleaned = [clean_agent_row(row, catalog, settings.as_of_date) for row in kept]

    exemption_checks = ladder.check_exemptions(
        exemptions_rows, {a.agent_id for a in cleaned}, settings.as_of_date
    )
    best = ladder.best_exemptions(exemption_checks)

    results = [evaluate_agent(a, directory, best.get(a.agent_id), settings) for a in cleaned]
    scoring.rank_queue(results)  # BR-20
    results.sort(key=lambda r: r.agent.agent_id)

    summary = build_summary(results, exemption_checks, rows_in_file, duplicates, settings)
    logger.info(
        "pipeline finished rows=%d duplicates=%d rejected=%d agents=%d queue=%d",
        rows_in_file, duplicates, len(rejected), len(results), summary["review_queue_size"],
    )
    return PipelineResult(
        rows_in_file=rows_in_file,
        file_row_counts={"agents": rows_in_file, "employees": len(employees_rows),
                         "connectors": len(connectors_rows), "exemptions": len(exemptions_rows)},
        duplicate_rows_removed=duplicates,
        rejected_rows=rejected,
        agents=results,
        exemptions=exemption_checks,
        summary=summary,
    )


def run_pipeline_from_bytes(files: dict[str, bytes], settings: RuleSettings) -> PipelineResult:
    """Parse the four uploaded files (keys: agents, employees, connectors, exemptions)."""
    return run_pipeline(
        read_csv(files["agents"], "agents"),
        read_csv(files["employees"], "employees"),
        read_csv(files["connectors"], "connectors"),
        read_csv(files["exemptions"], "exemptions"),
        settings,
    )
