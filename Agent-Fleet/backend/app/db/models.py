"""SQLAlchemy ORM tables.

The register stores the *computed* result of the rules engine, so reads are
simple queries and the rules stay in ``app.domain``. Generic column types
(``JSON``, ``Numeric``) keep the schema portable: PostgreSQL in production,
SQLite for fast local tests.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, Date, DateTime, Integer, Numeric, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for all tables."""


class ImportRun(Base):
    """One successful import; the latest row is the current register."""

    __tablename__ = "import_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    file_row_counts: Mapped[dict] = mapped_column(JSON, nullable=False)
    rejected_rows: Mapped[list] = mapped_column(JSON, nullable=False)
    decisions_kept: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    decisions_dropped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary: Mapped[dict] = mapped_column(JSON, nullable=False)  # section 8, frozen at import (BR-21)


class Agent(Base):
    """One agent in the register: cleaned fields plus every derived value."""

    __tablename__ = "agents"

    agent_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    agent_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False, default="", index=True)
    owner_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    owner_department: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    owner_status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    orphaned: Mapped[bool] = mapped_column(Boolean, nullable=False)
    environment: Mapped[str] = mapped_column(String(32), nullable=False, default="", index=True)

    created_date: Mapped[date | None] = mapped_column(Date)
    last_modified_date: Mapped[date | None] = mapped_column(Date)
    last_used_date: Mapped[date | None] = mapped_column(Date)
    last_activity_date: Mapped[date | None] = mapped_column(Date)
    days_inactive: Mapped[int | None] = mapped_column(Integer)
    stage: Mapped[str] = mapped_column(String(16), nullable=False, index=True)

    sensitivity: Mapped[str] = mapped_column(String(32), nullable=False)
    external_sharing: Mapped[bool] = mapped_column(Boolean, nullable=False)
    authentication: Mapped[str] = mapped_column(String(32), nullable=False)
    write_actions: Mapped[bool] = mapped_column(Boolean, nullable=False)
    connectors: Mapped[list] = mapped_column(JSON, nullable=False)  # [{name, risk_tier, in_catalog}]
    allocated_credits: Mapped[int] = mapped_column(Integer, nullable=False)
    monthly_cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    risk_score: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    risk_band: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    score_breakdown: Mapped[dict] = mapped_column(JSON, nullable=False)  # BR-17
    issues: Mapped[list] = mapped_column(JSON, nullable=False)  # BR-23
    notice_recipients: Mapped[list] = mapped_column(JSON, nullable=False)  # BR-18
    queue_reasons: Mapped[list] = mapped_column(JSON, nullable=False)  # BR-19
    queue_rank: Mapped[int | None] = mapped_column(Integer, index=True)  # BR-20

    exemption_id: Mapped[str | None] = mapped_column(String(64))
    exemption_expires_on: Mapped[date | None] = mapped_column(Date)


class Exemption(Base):
    """Every exemption row with its BR-14 verdict (shown on the data quality page)."""

    __tablename__ = "exemptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exemption_id: Mapped[str] = mapped_column(String(64), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    approved_by: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    expires_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(32), nullable=False)


class ReviewDecision(Base):
    """Reviewer decisions (BR-21). Append-only: the latest row per agent is current.

    No foreign key to ``agents`` on purpose: agents are replaced on every
    import, decisions must survive it.
    """

    __tablename__ = "review_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(255), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
