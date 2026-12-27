"""Engine vs independent oracle (``spec_oracle.py``), on real and random data.

The random packs are built from the nastiest values the spec mentions, plus
boundary dates around every ladder threshold, so hundreds of edge-case
combinations are exercised. A fixed seed list keeps the run reproducible.
"""

from __future__ import annotations

import random
from datetime import timedelta
from decimal import Decimal

import pytest

from app.cli import read_data_dir
from app.domain.csv_io import read_csv
from app.domain.models import RuleSettings
from app.domain.pipeline import run_pipeline
from tests.conftest import AS_OF, DATA_DIR, MAILBOX
from tests.spec_oracle import oracle

RULES = RuleSettings(as_of_date=AS_OF, credit_price_usd=Decimal("0.01"), governance_mailbox=MAILBOX)
SEEDS = range(300)


def _compare(agents, employees, connectors, exemptions):
    engine = run_pipeline(agents, employees, connectors, exemptions, RULES)
    expected_summary, expected_agents = oracle(agents, employees, connectors, exemptions,
                                               AS_OF, Decimal("0.01"), MAILBOX)
    assert engine.summary == expected_summary
    for result in engine.agents:
        want = expected_agents[result.agent.agent_id]
        got = {"stage": result.stage.value, "days_inactive": result.days_inactive,
               "risk_score": result.risk_score, "risk_band": result.risk_band.value,
               "owner_status": result.owner_status.value, "orphaned": result.orphaned,
               "issues": sorted(result.agent.issues), "notice_recipients": result.notice_recipients,
               "in_queue": result.in_queue, "credits": result.agent.allocated_credits}
        assert got == want, result.agent.agent_id


def test_supplied_data_matches_oracle():
    files = read_data_dir(DATA_DIR)
    _compare(*(read_csv(files[k], k) for k in ("agents", "employees", "connectors", "exemptions")))


# ---------------------------------------------------------------- random packs
def _days_ago(n: int) -> str:
    return (AS_OF - timedelta(days=n)).isoformat()


BOUNDARY_DAYS = [0, 1, 29, 30, 33, 34, 36, 37, 89, 90, 91, 400, -1, -30]  # negative = future
DATE_VALUES = (
    [_days_ago(n) for n in BOUNDARY_DAYS]
    + [f"{_days_ago(30)}T23:30:00-05:00", f"{_days_ago(29)}T01:00+05:30", f"{_days_ago(0)}T21:00:00-05:00",
       f"{_days_ago(40)}T10:00:00.123Z", f"{_days_ago(5)}T10:00"]
    + ["", "", "11/15/2026", "15-Nov-2026", "2026/11/15", "31/02/2026", "unknown", "2026-13-01", "2026-11-15 10:00"]
)
SENSITIVITY = ["Public", "internal", "CONFIDENTIAL", " Highly-Confidential ", "highly_confidential", "", "TBD",
               "Secret"]
BOOLEANS = ["Yes", "no", "Y", "N", "TRUE", "false", "1", "0", "", "maybe", "unknown"]
AUTH = ["SSO", "sso", "Service account", "SERVICE_ACCOUNT", "none", "None", "", "OAuth", "Anonymous"]
CREDITS = ["0", "100", "2500", "007", "1,200", "-50", "750.5", "n/a", "", " 300 "]
CONNECTOR_NAMES = ["Teams", "teams", " SharePoint ", "Salesforce", "Odoo", "Personal Dropbox", "personal dropbox ",
                   "Legacy FTP", ""]
STATUSES = ["Active", "Active", "On Leave", "Terminated", "active", "Contractor"]
EXPORTS = ["2026-12-15T06:00:00Z", "2026-12-15T06:45:00Z", "2026-12-14T23:00:00Z", "2026-12-15T01:30:00-05:00"]


def _random_pack(seed: int):
    rnd = random.Random(seed)
    emails = [f"p{i}@x.example" for i in range(12)]
    employees = []
    for i, email in enumerate(emails):
        manager = rnd.choice(emails[:i]) if i and rnd.random() < 0.8 else ""
        employees.append({"employee_email": email if rnd.random() < 0.9 else f" {email.upper()} ",
                          "full_name": email, "department": "D", "manager_email": manager,
                          "employment_status": rnd.choice(STATUSES), "termination_date": ""})
    connectors = [{"connector_name": n, "risk_tier": t, "category": "c"}
                  for n, t in (("Teams", "Low"), ("SharePoint", "Medium"), ("Salesforce", "High"), ("Odoo", "high"))]
    ids = [f"AGT-{i:04d}" for i in range(rnd.randint(1, 40))]
    agents = []
    for _ in range(rnd.randint(1, 60)):
        raw_id = rnd.choice(ids)
        raw_id = rnd.choice([raw_id, raw_id.lower(), f"  {raw_id} ", raw_id if rnd.random() < 0.97 else "  "])
        owner = rnd.choice(emails + ["", "ghost@x.example", " P1@X.EXAMPLE "])
        agents.append({
            "agent_id": raw_id, "agent_name": "n", "description": rnd.choice(["does x", "", "  "]),
            "owner_email": owner, "environment": "Production",
            "created_date": rnd.choice(DATE_VALUES), "last_modified_date": rnd.choice(DATE_VALUES),
            "last_used_date": rnd.choice(DATE_VALUES), "sensitivity_label": rnd.choice(SENSITIVITY),
            "external_sharing": rnd.choice(BOOLEANS), "authentication": rnd.choice(AUTH),
            "write_actions": rnd.choice(BOOLEANS),
            "data_sources": ";".join(rnd.sample(CONNECTOR_NAMES, rnd.randint(0, 4))),
            "allocated_credits": rnd.choice(CREDITS), "exported_at": rnd.choice(EXPORTS),
        })
    exemptions = [{"exemption_id": f"E{i}", "agent_id": rnd.choice(ids + ["AGT-9999", "", "agt-0001 "]),
                   "reason": "r", "approved_by": "a@x.example",
                   "expires_on": rnd.choice([_days_ago(-30), _days_ago(0), _days_ago(1), "", "bad",
                                             "2027-01-01T05:00Z"])}
                  for i in range(rnd.randint(0, 8))]
    return agents, employees, connectors, exemptions


@pytest.mark.parametrize("seed", SEEDS)
def test_random_pack_matches_oracle(seed):
    _compare(*_random_pack(seed))
