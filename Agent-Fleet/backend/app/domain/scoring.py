"""Risk score: BR-15 to BR-17, and review queue: BR-19 and BR-20."""

from __future__ import annotations

from app.domain.cleaning import highest_tier
from app.domain.models import AgentResult, CleanAgent, RiskBand, Stage

# BR-15 point tables. Keys are the normalised values from cleaning.py.
SENSITIVITY_POINTS = {"public": 0, "internal": 10, "confidential": 25, "highly confidential": 40}
AUTH_POINTS = {"sso": 0, "service account": 5, "none": 15}
CONNECTOR_POINTS = {None: 0, "Low": 0, "Medium": 5, "High": 10}
EXTERNAL_SHARING_POINTS = 20
WRITE_ACTIONS_POINTS = 10
ORPHANED_POINTS = 15
BLANK_DESCRIPTION_POINTS = 5
MAX_SCORE = 100

# BR-16: (lowest score in band, band), checked from the top down.
BAND_THRESHOLDS = ((75, RiskBand.CRITICAL), (50, RiskBand.HIGH), (25, RiskBand.MEDIUM), (0, RiskBand.LOW))

# BR-19: stages that put an agent in the queue on their own.
QUEUE_STAGES = frozenset({Stage.DISABLE, Stage.RETIRE, Stage.DATA_ISSUE})
# BR-20: band order for sorting, most severe first.
BAND_ORDER = {RiskBand.CRITICAL: 0, RiskBand.HIGH: 1, RiskBand.MEDIUM: 2, RiskBand.LOW: 3}


def score_breakdown(agent: CleanAgent, orphaned: bool) -> dict[str, int]:
    """BR-15 + BR-17: points for every factor, so a reviewer can see why."""
    return {
        "sensitivity": SENSITIVITY_POINTS[agent.sensitivity],
        "external_sharing": EXTERNAL_SHARING_POINTS if agent.external_sharing else 0,
        "authentication": AUTH_POINTS[agent.authentication],
        "write_actions": WRITE_ACTIONS_POINTS if agent.write_actions else 0,
        "connector_risk": CONNECTOR_POINTS[highest_tier(agent.connectors)],
        "orphaned": ORPHANED_POINTS if orphaned else 0,
        "blank_description": BLANK_DESCRIPTION_POINTS if not agent.description else 0,
    }


def risk_score(breakdown: dict[str, int]) -> int:
    """BR-16: total points capped at 100."""
    return min(sum(breakdown.values()), MAX_SCORE)


def risk_band(score: int) -> RiskBand:
    """BR-16: Low 0-24, Medium 25-49, High 50-74, Critical 75-100."""
    for lowest, band in BAND_THRESHOLDS:
        if score >= lowest:
            return band
    return RiskBand.LOW


def queue_reasons(band: RiskBand, orphaned: bool, stage: Stage) -> list[str]:
    """BR-19: why an agent is in the review queue (empty list = not in queue).

    Exempt agents have stage Exempt, so they only enter on risk or orphaning.
    """
    reasons: list[str] = []
    if band in (RiskBand.HIGH, RiskBand.CRITICAL):
        reasons.append(f"RISK_{band.name}")
    if orphaned:
        reasons.append("ORPHANED")
    if stage in QUEUE_STAGES:
        reasons.append(f"STAGE_{stage.name}")
    return reasons


def queue_sort_key(result: AgentResult) -> tuple:
    """BR-20: band, score desc, days inactive desc (unknown last), agent_id."""
    days = result.days_inactive
    days_key = (0, -days) if days is not None else (1, 0)
    return (BAND_ORDER[result.risk_band], -result.risk_score, days_key, result.agent.agent_id)


def rank_queue(results: list[AgentResult]) -> list[AgentResult]:
    """Sort queue members by BR-20 and stamp ``queue_rank`` (1 = first)."""
    queue = sorted((r for r in results if r.in_queue), key=queue_sort_key)
    for rank, result in enumerate(queue, start=1):
        result.queue_rank = rank
    return queue
