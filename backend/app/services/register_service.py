"""Read side of the register plus reviewer decisions (BR-21) and CSV export."""

from __future__ import annotations

import csv
import io
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import Agent, Exemption, ReviewDecision
from app.domain.models import Decision

logger = logging.getLogger(__name__)

SORTABLE_COLUMNS = {
    "agent_id": Agent.agent_id,
    "agent_name": Agent.agent_name,
    "owner_email": Agent.owner_email,
    "environment": Agent.environment,
    "stage": Agent.stage,
    "days_inactive": Agent.days_inactive,
    "risk_score": Agent.risk_score,
    "allocated_credits": Agent.allocated_credits,
    "queue_rank": Agent.queue_rank,
}
KEEP_NOTE_MIN_LENGTH = 10  # BR-21


class DecisionError(ValueError):
    """A decision that breaks BR-21."""


@dataclass(frozen=True)
class AgentFilters:
    """Register filters (US-3). ``None`` means 'do not filter'."""

    stage: str | None = None
    risk_band: str | None = None
    owner_status: str | None = None
    environment: str | None = None
    q: str | None = None
    in_queue: bool | None = None


def _apply_filters(query: Select, filters: AgentFilters) -> Select:
    exact = {"stage": Agent.stage, "risk_band": Agent.risk_band,
             "owner_status": Agent.owner_status, "environment": Agent.environment}
    for name, column in exact.items():
        value = getattr(filters, name)
        if value:
            query = query.where(column == value)
    if filters.in_queue is not None:
        query = query.where(Agent.queue_rank.is_not(None) if filters.in_queue else Agent.queue_rank.is_(None))
    if filters.q and filters.q.strip():
        # Free text over id, name, owner and description (case-insensitive, portable).
        # Escape LIKE wildcards so '%' or '_' in the search box are literal characters.
        term = filters.q.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{term}%"
        query = query.where(or_(*(func.lower(c).like(pattern, escape="\\") for c in
                                  (Agent.agent_id, Agent.agent_name, Agent.owner_email, Agent.description))))
    return query


def latest_decisions(session: Session, agent_ids: list[str] | None = None) -> dict[str, ReviewDecision]:
    """Current (latest) decision per agent."""
    query = select(ReviewDecision).order_by(ReviewDecision.agent_id, ReviewDecision.id)
    if agent_ids is not None:
        query = query.where(ReviewDecision.agent_id.in_(agent_ids))
    return {d.agent_id: d for d in session.scalars(query)}  # later ids overwrite earlier


def list_agents(session: Session, filters: AgentFilters, sort: str, descending: bool,
                page: int, page_size: int) -> tuple[list[Agent], int]:
    """One page of the register, plus the total matching count."""
    base = _apply_filters(select(Agent), filters)
    total = session.scalar(select(func.count()).select_from(base.subquery())) or 0
    column = SORTABLE_COLUMNS.get(sort, Agent.agent_id)
    order = column.desc().nulls_last() if descending else column.asc().nulls_last()
    rows = session.scalars(base.order_by(order, Agent.agent_id).offset((page - 1) * page_size).limit(page_size))
    return list(rows), total


def get_agent(session: Session, agent_id: str) -> Agent | None:
    return session.get(Agent, agent_id.strip().upper())


def decision_history(session: Session, agent_id: str) -> list[ReviewDecision]:
    query = select(ReviewDecision).where(ReviewDecision.agent_id == agent_id).order_by(ReviewDecision.id.desc())
    return list(session.scalars(query))


def agent_exemptions(session: Session, agent_id: str) -> list[Exemption]:
    return list(session.scalars(select(Exemption).where(Exemption.agent_id == agent_id).order_by(Exemption.id)))


def review_queue(session: Session, include_decided: bool = False) -> list[tuple[Agent, ReviewDecision | None]]:
    """BR-19/BR-20: queue in stored rank order; open queue hides decided agents."""
    agents = list(session.scalars(select(Agent).where(Agent.queue_rank.is_not(None)).order_by(Agent.queue_rank)))
    decisions = latest_decisions(session, [a.agent_id for a in agents])
    return [(a, decisions.get(a.agent_id)) for a in agents if include_decided or a.agent_id not in decisions]


def record_decision(session: Session, agent: Agent, decision: Decision, reviewer: str, note: str) -> ReviewDecision:
    """BR-21: append a decision; Keep needs a note of at least 10 characters."""
    reviewer, note = reviewer.strip(), note.strip()
    if not reviewer:
        raise DecisionError("reviewer is required")
    if decision is Decision.KEEP and len(note) < KEEP_NOTE_MIN_LENGTH:
        raise DecisionError(f"Keep needs a note of at least {KEEP_NOTE_MIN_LENGTH} characters")
    row = ReviewDecision(agent_id=agent.agent_id, decision=decision.value, reviewer=reviewer,
                         note=note, decided_at=datetime.now(UTC))
    session.add(row)
    session.flush()
    logger.info("decision recorded agent=%s decision=%s reviewer=%s", agent.agent_id, decision.value, reviewer)
    return row


EXPORT_COLUMNS = (
    "agent_id", "agent_name", "description", "owner_email", "owner_name", "owner_status", "orphaned",
    "environment", "created_date", "last_modified_date", "last_used_date", "last_activity_date",
    "days_inactive", "stage", "sensitivity", "external_sharing", "authentication", "write_actions",
    "data_sources", "allocated_credits", "monthly_cost_usd", "risk_score", "risk_band", "issues",
    "notice_recipients", "queue_rank", "queue_reasons", "exemption_id", "decision",
)


def _safe_cell(value: object) -> str:
    """Stop spreadsheet formula injection: prefix cells starting with = + - @."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def export_register_csv(session: Session) -> str:
    """US-8: the cleaned register as CSV text, one row per agent."""
    decisions = latest_decisions(session)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(EXPORT_COLUMNS)
    for agent in session.scalars(select(Agent).order_by(Agent.agent_id)):
        decision = decisions.get(agent.agent_id)
        values = {
            **{c: getattr(agent, c) for c in EXPORT_COLUMNS if hasattr(agent, c)},
            "data_sources": ";".join(c["name"] for c in agent.connectors),
            "issues": ";".join(agent.issues),
            "notice_recipients": ";".join(agent.notice_recipients),
            "queue_reasons": ";".join(agent.queue_reasons),
            "decision": decision.decision if decision else "",
        }
        writer.writerow(_safe_cell(values[c]) for c in EXPORT_COLUMNS)
    return buffer.getvalue()
