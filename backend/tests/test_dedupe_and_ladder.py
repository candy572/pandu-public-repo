"""BR-02 duplicates and BR-11 to BR-14 inactivity ladder."""

from __future__ import annotations

from datetime import date

import pytest

from app.domain import ladder
from app.domain.cleaning import clean_agent_row
from app.domain.dedupe import deduplicate
from app.domain.models import ExemptionStatus, Stage
from tests.conftest import AS_OF, make_row


class TestBR02Duplicates:
    def test_latest_exported_at_wins_even_if_earlier_in_file(self):
        rows = [make_row(agent_id="AGT-1", agent_name="new", exported_at="2026-12-15T06:45:00Z"),
                make_row(agent_id="agt-1 ", agent_name="old", exported_at="2026-12-15T06:00:00Z")]
        kept, removed = deduplicate(rows)
        assert removed == 1 and kept[0]["agent_name"] == "new"

    def test_tie_keeps_row_later_in_file(self):
        rows = [make_row(agent_id="AGT-1", agent_name="first"), make_row(agent_id="AGT-1", agent_name="second")]
        kept, _ = deduplicate(rows)
        assert kept[0]["agent_name"] == "second"

    def test_exported_at_compared_as_instants_not_text(self):
        # 01:00-05:00 is 06:00Z, which is later than 05:30Z although it sorts earlier as text.
        rows = [make_row(agent_id="AGT-1", agent_name="utc", exported_at="2026-12-15T05:30:00Z"),
                make_row(agent_id="AGT-1", agent_name="offset", exported_at="2026-12-15T01:00:00-05:00")]
        kept, _ = deduplicate(rows)
        assert kept[0]["agent_name"] == "offset"

    def test_distinct_agents_untouched(self):
        kept, removed = deduplicate([make_row(agent_id="AGT-1"), make_row(agent_id="AGT-2")])
        assert removed == 0 and len(kept) == 2


def _agent(catalog, **dates):
    return clean_agent_row(make_row(**dates), catalog, AS_OF)


class TestBR11LastActivity:
    def test_later_of_used_and_modified(self, catalog):
        # Spec example: used 11-10, modified 11-20 -> 11-20, 25 days, Active.
        agent = _agent(catalog, last_used_date="2026-11-10", last_modified_date="2026-11-20")
        last, issue = ladder.last_activity_date(agent)
        assert (last, issue) == (date(2026, 11, 20), None)
        assert ladder.days_inactive(last, AS_OF) == 25

    def test_falls_back_to_created(self, catalog):
        agent = _agent(catalog, last_used_date="", last_modified_date="bad", created_date="2026-01-05")
        assert ladder.last_activity_date(agent) == (date(2026, 1, 5), None)

    def test_no_usable_dates(self, catalog):
        agent = _agent(catalog, last_used_date="", last_modified_date="31/02/2026", created_date="unknown")
        assert ladder.last_activity_date(agent) == (None, "NO_USABLE_DATES")
        assert ladder.stage_for(None) is Stage.DATA_ISSUE

    def test_future_date_is_ignored_for_activity(self, catalog):
        agent = _agent(catalog, last_used_date="2027-01-01", last_modified_date="2026-10-01")
        assert ladder.last_activity_date(agent)[0] == date(2026, 10, 1)


class TestBR12BR13Stages:
    @pytest.mark.parametrize(
        ("days", "stage"),
        [(0, Stage.ACTIVE), (29, Stage.ACTIVE), (30, Stage.NOTIFY), (33, Stage.NOTIFY), (34, Stage.WARN),
         (36, Stage.WARN), (37, Stage.DISABLE), (89, Stage.DISABLE), (90, Stage.RETIRE), (400, Stage.RETIRE)],
    )
    def test_boundaries(self, days, stage):
        assert ladder.stage_for(days) is stage

    def test_same_day_is_zero(self):
        assert ladder.days_inactive(AS_OF, AS_OF) == 0


def _exemption(agent_id, expires_on, exemption_id="EXM-1"):
    return {"exemption_id": exemption_id, "agent_id": agent_id, "reason": "r",
            "approved_by": "a@x.example", "expires_on": expires_on}


class TestBR14Exemptions:
    def test_statuses(self):
        rows = [
            _exemption("AGT-0999", "2027-01-01", "unknown"),
            _exemption("AGT-1", "2026-12-14", "expired-yesterday"),
            _exemption("AGT-1", "", "blank"),
            _exemption("AGT-1", "not-a-date", "invalid"),
            _exemption("agt-1 ", "2026-12-15", "expires-today"),
        ]
        checks = ladder.check_exemptions(rows, {"AGT-1"}, AS_OF)
        assert [c.status for c in checks] == [
            ExemptionStatus.UNKNOWN_AGENT, ExemptionStatus.EXPIRED, ExemptionStatus.EXPIRED,
            ExemptionStatus.EXPIRED, ExemptionStatus.VALID,
        ]

    def test_expiry_checked_before_unknown_agent(self):
        # Product decision: an expired exemption for an unknown agent counts as expired only.
        checks = ladder.check_exemptions([_exemption("AGT-9", "2020-01-01"), _exemption("AGT-9", "")],
                                         {"AGT-1"}, AS_OF)
        assert [c.status for c in checks] == [ExemptionStatus.EXPIRED, ExemptionStatus.EXPIRED]

    def test_latest_valid_expiry_wins(self):
        rows = [_exemption("AGT-1", "2027-01-01", "a"), _exemption("AGT-1", "2027-06-01", "b"),
                _exemption("AGT-1", "2026-01-01", "old")]
        best = ladder.best_exemptions(ladder.check_exemptions(rows, {"AGT-1"}, AS_OF))
        assert best["AGT-1"].exemption_id == "b"

    @pytest.mark.parametrize("stage", [Stage.NOTIFY, Stage.WARN, Stage.DISABLE, Stage.RETIRE])
    def test_exemption_moves_ladder_stages_to_exempt(self, stage):
        check = ladder.check_exemptions([_exemption("AGT-1", "2027-01-01")], {"AGT-1"}, AS_OF)[0]
        assert ladder.apply_exemption(stage, check) is Stage.EXEMPT

    @pytest.mark.parametrize("stage", [Stage.ACTIVE, Stage.DATA_ISSUE])
    def test_exemption_does_not_change_active_or_data_issue(self, stage):
        check = ladder.check_exemptions([_exemption("AGT-1", "2027-01-01")], {"AGT-1"}, AS_OF)[0]
        assert ladder.apply_exemption(stage, check) is stage
