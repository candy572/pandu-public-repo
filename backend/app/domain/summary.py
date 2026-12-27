"""Money and reporting: BR-22 to BR-24, and the section 8 summary JSON."""

from __future__ import annotations

from collections import Counter
from decimal import ROUND_HALF_UP, Decimal

from app.domain.models import AgentResult, ExemptionCheck, ExemptionStatus, RiskBand, RuleSettings, Stage
from app.domain.people import NOTICE_STAGES

RECLAIMABLE_STAGES = frozenset({Stage.DISABLE, Stage.RETIRE})
_CENT = Decimal("0.01")


def round_money(value: Decimal) -> Decimal:
    """BR-22/BR-24: round half up to 2 decimal places (not banker's rounding)."""
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def monthly_cost(credits: int, settings: RuleSettings) -> Decimal:
    """BR-22: monthly cost = allocated credits x CREDIT_PRICE_USD."""
    return round_money(Decimal(credits) * settings.credit_price_usd)


def build_summary(
    results: list[AgentResult],
    exemptions: list[ExemptionCheck],
    rows_in_file: int,
    duplicate_rows_removed: int,
    settings: RuleSettings,
) -> dict[str, object]:
    """Build ``GET /api/summary`` exactly as section 8 specifies.

    Decisions are deliberately not an input: they never change the figures (BR-21).
    """
    stage_counts = Counter(r.stage for r in results)
    band_counts = Counter(r.risk_band for r in results)
    total_score = sum(r.risk_score for r in results)
    average = round_money(Decimal(total_score) / len(results)) if results else Decimal("0.00")
    queue = sorted((r for r in results if r.in_queue), key=lambda r: r.queue_rank or 0)
    notified = [r for r in results if r.notice_recipients]
    mailbox = settings.governance_mailbox.lower()
    reclaimable = sum(r.agent.allocated_credits for r in results if r.stage in RECLAIMABLE_STAGES)
    issue_counts = Counter(code for r in results for code in r.agent.issues)
    exemption_counts = Counter(e.status for e in exemptions)

    return {
        "as_of_date": settings.as_of_date.isoformat(),
        "rows_in_file": rows_in_file,
        "duplicate_rows_removed": duplicate_rows_removed,
        "agents_in_register": len(results),
        "stage_counts": {stage.value: stage_counts.get(stage, 0) for stage in Stage},
        "risk_band_counts": {band.value: band_counts.get(band, 0) for band in RiskBand},
        "average_risk_score": float(average),
        "orphaned_agents": sum(1 for r in results if r.orphaned),
        "review_queue_size": len(queue),
        "review_queue_top_10": [r.agent.agent_id for r in queue[:10]],
        "notifications_by_stage": {
            stage.value: sum(1 for r in notified if r.stage is stage) for stage in NOTICE_STAGES
        },
        "notifications_to_governance_mailbox": sum(1 for r in notified if mailbox in r.notice_recipients),
        "total_allocated_credits": sum(r.agent.allocated_credits for r in results),
        "reclaimable_credits": reclaimable,
        "reclaimable_usd": float(round_money(Decimal(reclaimable) * settings.credit_price_usd)),
        "issue_counts": dict(sorted(issue_counts.items())),
        "exemption_issue_counts": {
            ExemptionStatus.UNKNOWN_AGENT.value: exemption_counts.get(ExemptionStatus.UNKNOWN_AGENT, 0),
            ExemptionStatus.EXPIRED.value: exemption_counts.get(ExemptionStatus.EXPIRED, 0),
        },
        "valid_exemptions": sum(1 for r in results if r.exemption is not None),
    }
