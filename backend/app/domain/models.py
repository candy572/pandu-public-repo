"""Plain data types used by the rules engine.

The domain layer is framework-free: no FastAPI, no SQLAlchemy. Every rule in
``BUILD_SPEC.md`` section 6 works on these dataclasses so it can be unit
tested in isolation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum


class Stage(str, Enum):
    """Inactivity ladder stages (BR-13, BR-14, BR-11)."""

    ACTIVE = "Active"
    NOTIFY = "Notify"
    WARN = "Warn"
    DISABLE = "Disable"
    RETIRE = "Retire"
    EXEMPT = "Exempt"
    DATA_ISSUE = "Data issue"


class RiskBand(str, Enum):
    """Risk bands (BR-16), declared from lowest to highest."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class OwnerStatus(str, Enum):
    """Owner status derived from the HR directory (BR-10)."""

    ACTIVE = "Active"
    TERMINATED = "Terminated"
    UNKNOWN = "Unknown"


class ExemptionStatus(str, Enum):
    """Outcome of checking one exemption row (BR-14)."""

    VALID = "VALID"
    EXPIRED = "EXEMPTION_EXPIRED"
    UNKNOWN_AGENT = "EXEMPTION_UNKNOWN_AGENT"


class Decision(str, Enum):
    """Reviewer decisions (BR-21)."""

    KEEP = "Keep"
    DISABLE = "Disable"
    RETIRE = "Retire"


@dataclass(frozen=True)
class RuleSettings:
    """Configurable values from the spec's configuration table."""

    as_of_date: date
    credit_price_usd: Decimal
    governance_mailbox: str


@dataclass(frozen=True)
class Employee:
    """One row of the HR directory, normalised."""

    email: str
    full_name: str
    department: str
    manager_email: str
    employment_status: str


@dataclass(frozen=True)
class ConnectorUse:
    """A connector used by an agent, resolved against the catalog (BR-09)."""

    name: str
    risk_tier: str
    in_catalog: bool


@dataclass
class CleanAgent:
    """An agent row after BR-01..BR-09 cleaning (before derived rules)."""

    agent_id: str
    agent_name: str
    description: str
    owner_email: str
    environment: str
    created_date: date | None
    last_modified_date: date | None
    last_used_date: date | None
    sensitivity: str
    external_sharing: bool
    authentication: str
    write_actions: bool
    connectors: list[ConnectorUse]
    allocated_credits: int
    issues: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ExemptionCheck:
    """One exemption row with its BR-14 verdict."""

    exemption_id: str
    agent_id: str
    reason: str
    approved_by: str
    expires_on: date | None
    status: ExemptionStatus


@dataclass
class AgentResult:
    """Fully evaluated agent: cleaned fields plus every derived value."""

    agent: CleanAgent
    owner_status: OwnerStatus
    owner_name: str
    owner_department: str
    orphaned: bool
    last_activity_date: date | None
    days_inactive: int | None
    stage: Stage
    exemption: ExemptionCheck | None
    score_breakdown: dict[str, int]
    risk_score: int
    risk_band: RiskBand
    notice_recipients: list[str]
    queue_reasons: list[str]
    queue_rank: int | None = None

    @property
    def in_queue(self) -> bool:
        return bool(self.queue_reasons)


@dataclass
class PipelineResult:
    """Everything one import produces."""

    rows_in_file: int
    file_row_counts: dict[str, int]
    duplicate_rows_removed: int
    rejected_rows: list[dict[str, str]]
    agents: list[AgentResult]
    exemptions: list[ExemptionCheck]
    summary: dict[str, object]
