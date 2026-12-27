"""Pydantic request/response models: the public API contract."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.domain.models import Decision

NO_NUL = r"^[^\x00]*$"  # text that PostgreSQL can store


class _Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DecisionOut(_Orm):
    id: int
    agent_id: str
    decision: str
    reviewer: str
    note: str
    decided_at: datetime


class DecisionIn(BaseModel):
    """BR-21 request body. The 10-character Keep note rule is checked in the service."""

    decision: Decision
    # No NUL characters: PostgreSQL text cannot store them (found by Schemathesis as a 500).
    reviewer: str = Field(min_length=1, max_length=255, pattern=NO_NUL)
    note: str = Field(default="", max_length=2000, pattern=NO_NUL)


class AgentListItem(_Orm):
    agent_id: str
    agent_name: str
    owner_email: str
    owner_status: str
    orphaned: bool
    environment: str
    stage: str
    days_inactive: int | None
    risk_score: int
    risk_band: str
    allocated_credits: int
    issues: list[str]
    queue_rank: int | None


class AgentPage(BaseModel):
    items: list[AgentListItem]
    total: int
    page: int
    page_size: int


class ConnectorOut(BaseModel):
    name: str
    risk_tier: str
    in_catalog: bool


class ExemptionOut(_Orm):
    exemption_id: str
    agent_id: str
    reason: str
    approved_by: str
    expires_on: date | None
    status: str


class AgentDetail(AgentListItem):
    description: str
    owner_name: str
    owner_department: str
    created_date: date | None
    last_modified_date: date | None
    last_used_date: date | None
    last_activity_date: date | None
    sensitivity: str
    external_sharing: bool
    authentication: str
    write_actions: bool
    connectors: list[ConnectorOut]
    monthly_cost_usd: Decimal
    score_breakdown: dict[str, int]
    notice_recipients: list[str]
    queue_reasons: list[str]
    exemption_id: str | None
    exemption_expires_on: date | None
    exemptions: list[ExemptionOut] = []
    current_decision: DecisionOut | None = None
    decision_history: list[DecisionOut] = []


class QueueItem(BaseModel):
    rank: int
    agent: AgentListItem
    queue_reasons: list[str]
    decision: DecisionOut | None


class ImportOut(BaseModel):
    import_id: int
    rows_in_file: int
    duplicate_rows_removed: int
    rejected_rows: int
    agents_in_register: int
    issues_logged: int
    exemptions_read: int
    decisions_kept: int
    decisions_dropped: int


class DataQualityOut(BaseModel):
    import_id: int
    imported_at: datetime
    file_row_counts: dict[str, int]
    rows_in_file: int
    duplicate_rows_removed: int
    agents_in_register: int
    rejected_rows: list[dict[str, str]]
    issue_counts: dict[str, int]
    exemption_issue_counts: dict[str, int]
    valid_exemptions: int
    exemptions: list[ExemptionOut]


class ErrorOut(BaseModel):
    """Every error body. ``detail`` is a message, or FastAPI's list of field errors on 422."""

    detail: str | list[dict[str, Any]]
