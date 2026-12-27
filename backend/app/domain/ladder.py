"""Inactivity ladder: BR-11 to BR-14."""

from __future__ import annotations

from datetime import date

from app.domain.cleaning import clean_text, normalise_agent_id, normalise_email, parse_iso_date
from app.domain.models import CleanAgent, ExemptionCheck, ExemptionStatus, Stage

# BR-13: (first day of the stage, stage), checked from the top down.
STAGE_THRESHOLDS: tuple[tuple[int, Stage], ...] = (
    (90, Stage.RETIRE),
    (37, Stage.DISABLE),
    (34, Stage.WARN),
    (30, Stage.NOTIFY),
    (0, Stage.ACTIVE),
)
EXEMPTIBLE_STAGES = frozenset({Stage.NOTIFY, Stage.WARN, Stage.DISABLE, Stage.RETIRE})


def last_activity_date(agent: CleanAgent) -> tuple[date | None, str | None]:
    """BR-11: later of last used / last modified, else created, else a data issue."""
    candidates = [d for d in (agent.last_used_date, agent.last_modified_date) if d]
    if candidates:
        return max(candidates), None
    if agent.created_date:
        return agent.created_date, None
    return None, "NO_USABLE_DATES"


def days_inactive(last_activity: date | None, as_of: date) -> int | None:
    """BR-12: whole days between last activity and AS_OF_DATE (same day = 0)."""
    return None if last_activity is None else (as_of - last_activity).days


def stage_for(days: int | None) -> Stage:
    """BR-13: map days inactive to a stage; no usable date -> Data issue (BR-11)."""
    if days is None:
        return Stage.DATA_ISSUE
    for first_day, stage in STAGE_THRESHOLDS:
        if days >= first_day:
            return stage
    return Stage.ACTIVE  # unreachable: future dates are blanked by BR-04


def check_exemptions(
    rows: list[dict[str, str]], known_agents: set[str], as_of: date
) -> list[ExemptionCheck]:
    """BR-14: give every exemption row a verdict.

    Order of checks (product decision, see README Assumptions): expired /
    blank / invalid ``expires_on`` first, then unknown agent. An exemption
    expiring *on* AS_OF_DATE is still valid.
    """
    checks: list[ExemptionCheck] = []
    for row in rows:
        agent_id = normalise_agent_id(row.get("agent_id"))
        expires_on = parse_iso_date(row.get("expires_on"))
        if expires_on is None or expires_on < as_of:
            status = ExemptionStatus.EXPIRED
        elif agent_id not in known_agents:
            status = ExemptionStatus.UNKNOWN_AGENT
        else:
            status = ExemptionStatus.VALID
        checks.append(
            ExemptionCheck(
                exemption_id=clean_text(row.get("exemption_id")),
                agent_id=agent_id,
                reason=clean_text(row.get("reason")),
                approved_by=normalise_email(row.get("approved_by")),
                expires_on=expires_on,
                status=status,
            )
        )
    return checks


def best_exemptions(checks: list[ExemptionCheck]) -> dict[str, ExemptionCheck]:
    """BR-14: per agent, the valid exemption with the latest ``expires_on``."""
    best: dict[str, ExemptionCheck] = {}
    for check in checks:
        if check.status is not ExemptionStatus.VALID:
            continue
        current = best.get(check.agent_id)
        # VALID always has an expires_on, so the comparison is safe.
        if current is None or check.expires_on > current.expires_on:  # type: ignore[operator]
            best[check.agent_id] = check
    return best


def apply_exemption(stage: Stage, exemption: ExemptionCheck | None) -> Stage:
    """BR-14: a valid exemption turns Notify/Warn/Disable/Retire into Exempt."""
    if exemption is not None and stage in EXEMPTIBLE_STAGES:
        return Stage.EXEMPT
    return stage
