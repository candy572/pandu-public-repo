"""Import use case: run the rules engine and replace the register atomically."""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import Agent, Exemption, ImportRun, ReviewDecision
from app.domain.models import AgentResult, PipelineResult
from app.domain.pipeline import run_pipeline_from_bytes
from app.domain.summary import monthly_cost

logger = logging.getLogger(__name__)
IMPORT_LOCK_ID = 7_731_001  # any constant; identifies the "replace register" critical section


def _lock_register(session: Session) -> None:
    """Serialise concurrent imports on PostgreSQL (lock released at commit/rollback).

    Without it two simultaneous uploads could both delete and re-insert agents
    and fail on the primary key. SQLite already serialises writers.
    """
    if session.get_bind().dialect.name == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": IMPORT_LOCK_ID})


def _agent_row(result: AgentResult, settings: Settings) -> Agent:
    """Map one evaluated agent onto its table row."""
    agent = result.agent
    exemption = result.exemption
    return Agent(
        agent_id=agent.agent_id,
        agent_name=agent.agent_name,
        description=agent.description,
        owner_email=agent.owner_email,
        owner_name=result.owner_name,
        owner_department=result.owner_department,
        owner_status=result.owner_status.value,
        orphaned=result.orphaned,
        environment=agent.environment,
        created_date=agent.created_date,
        last_modified_date=agent.last_modified_date,
        last_used_date=agent.last_used_date,
        last_activity_date=result.last_activity_date,
        days_inactive=result.days_inactive,
        stage=result.stage.value,
        sensitivity=agent.sensitivity,
        external_sharing=agent.external_sharing,
        authentication=agent.authentication,
        write_actions=agent.write_actions,
        connectors=[{"name": c.name, "risk_tier": c.risk_tier, "in_catalog": c.in_catalog}
                    for c in agent.connectors],
        allocated_credits=agent.allocated_credits,
        monthly_cost_usd=monthly_cost(agent.allocated_credits, settings.rule_settings()),
        risk_score=result.risk_score,
        risk_band=result.risk_band.value,
        score_breakdown=result.score_breakdown,
        issues=list(agent.issues),
        notice_recipients=result.notice_recipients,
        queue_reasons=result.queue_reasons,
        queue_rank=result.queue_rank,
        exemption_id=exemption.exemption_id if exemption else None,
        exemption_expires_on=exemption.expires_on if exemption else None,
    )


def _replace_register(session: Session, result: PipelineResult, settings: Settings) -> tuple[int, int]:
    """Swap in the new register; keep decisions only for agents still exported (BR-21)."""
    agent_ids = [r.agent.agent_id for r in result.agents]
    total_before = session.scalar(select(func.count()).select_from(ReviewDecision)) or 0
    dropped = session.execute(
        delete(ReviewDecision).where(ReviewDecision.agent_id.not_in(agent_ids))
    ).rowcount or 0

    session.execute(delete(Agent))
    session.execute(delete(Exemption))
    session.add_all(_agent_row(r, settings) for r in result.agents)
    session.add_all(
        Exemption(exemption_id=e.exemption_id, agent_id=e.agent_id, reason=e.reason,
                  approved_by=e.approved_by, expires_on=e.expires_on, status=e.status.value)
        for e in result.exemptions
    )
    return total_before - dropped, dropped


def import_files(session: Session, files: dict[str, bytes], settings: Settings) -> dict[str, object]:
    """Run the pipeline on the four files and persist it in the caller's transaction.

    Raises ``CsvFormatError`` (nothing is written) when a file is unreadable.
    """
    started = time.perf_counter()
    result = run_pipeline_from_bytes(files, settings.rule_settings())
    _lock_register(session)
    kept, dropped = _replace_register(session, result, settings)

    run = ImportRun(
        imported_at=datetime.now(UTC),
        file_row_counts=result.file_row_counts,
        rejected_rows=result.rejected_rows,
        decisions_kept=kept,
        decisions_dropped=dropped,
        summary=result.summary,
    )
    session.add(run)
    session.flush()
    logger.info("import %d stored agents=%d decisions_kept=%d decisions_dropped=%d in %.2fs",
                run.id, len(result.agents), kept, dropped, time.perf_counter() - started)
    return {
        "import_id": run.id,
        "rows_in_file": result.rows_in_file,
        "duplicate_rows_removed": result.duplicate_rows_removed,
        "rejected_rows": len(result.rejected_rows),
        "agents_in_register": len(result.agents),
        "issues_logged": sum(len(r.agent.issues) for r in result.agents),
        "exemptions_read": len(result.exemptions),
        "decisions_kept": kept,
        "decisions_dropped": dropped,
    }


def latest_run(session: Session) -> ImportRun | None:
    """The import run that produced the current register."""
    return session.scalars(select(ImportRun).order_by(ImportRun.id.desc()).limit(1)).first()
