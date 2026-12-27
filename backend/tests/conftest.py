"""Shared fixtures: rule settings, a raw agent row builder and a small directory."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.domain.models import Employee, RuleSettings

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
AS_OF = date(2026, 12, 15)
MAILBOX = "ai-governance@kestrelridge.example"


@pytest.fixture
def settings() -> RuleSettings:
    return RuleSettings(as_of_date=AS_OF, credit_price_usd=Decimal("0.01"), governance_mailbox=MAILBOX)


@pytest.fixture
def catalog() -> dict[str, tuple[str, str]]:
    return {
        "salesforce": ("Salesforce", "High"),
        "teams": ("Teams", "Low"),
        "sharepoint": ("SharePoint", "Medium"),
    }


def make_row(**overrides: str) -> dict[str, str]:
    """A clean agents.csv row; override any column to test one rule."""
    row = {
        "agent_id": "AGT-0001",
        "agent_name": "Test Agent",
        "description": "Does things.",
        "owner_email": "owner@x.example",
        "environment": "Production",
        "created_date": "2026-01-01",
        "last_modified_date": "2026-12-01",
        "last_used_date": "2026-12-10",
        "sensitivity_label": "Public",
        "external_sharing": "No",
        "authentication": "SSO",
        "write_actions": "No",
        "data_sources": "Teams",
        "allocated_credits": "100",
        "exported_at": "2026-12-15T06:00:00Z",
    }
    row.update(overrides)
    return row


def employee(email: str, status: str = "Active", manager: str = "") -> Employee:
    return Employee(email=email, full_name=email.split("@")[0], department="IT",
                    manager_email=manager, employment_status=status)


@pytest.fixture
def directory() -> dict[str, Employee]:
    """owner -> boss -> chief; plus a terminated owner whose manager is reachable."""
    people = [
        employee("chief@x.example"),
        employee("boss@x.example", manager="chief@x.example"),
        employee("owner@x.example", manager="boss@x.example"),
        employee("leaver@x.example", "Terminated", manager="boss@x.example"),
        employee("onleave@x.example", "On Leave", manager="boss@x.example"),
        employee("gone-boss@x.example", "Terminated", manager="chief@x.example"),
        employee("orphan-leaver@x.example", "Terminated", manager="gone-boss@x.example"),
    ]
    return {p.email: p for p in people}
