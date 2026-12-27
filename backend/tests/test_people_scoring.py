"""BR-10 ownership, BR-15..BR-17 scoring, BR-18 notices, BR-19/BR-20 queue."""

from __future__ import annotations

from app.domain import people, scoring
from app.domain.cleaning import clean_agent_row
from app.domain.models import OwnerStatus, RiskBand, Stage
from app.domain.pipeline import evaluate_agent
from tests.conftest import AS_OF, MAILBOX, make_row


class TestBR10Owner:
    def test_statuses(self, directory):
        assert people.owner_status("owner@x.example", directory) == (OwnerStatus.ACTIVE, None)
        assert people.owner_status("onleave@x.example", directory) == (OwnerStatus.ACTIVE, None)
        assert people.owner_status("leaver@x.example", directory) == (OwnerStatus.TERMINATED, "OWNER_TERMINATED")
        assert people.owner_status("", directory) == (OwnerStatus.UNKNOWN, "OWNER_MISSING")
        assert people.owner_status("ghost@x.example", directory) == (OwnerStatus.UNKNOWN, "OWNER_NOT_FOUND")

    def test_orphaned(self):
        assert not people.is_orphaned(OwnerStatus.ACTIVE)
        assert people.is_orphaned(OwnerStatus.TERMINATED) and people.is_orphaned(OwnerStatus.UNKNOWN)


class TestBR15BR16Scoring:
    def test_spec_worked_example_is_55_high(self, catalog):
        row = make_row(sensitivity_label="Confidential", external_sharing="Yes", authentication="SSO",
                       write_actions="No", data_sources="Salesforce;Teams")
        breakdown = scoring.score_breakdown(clean_agent_row(row, catalog, AS_OF), orphaned=False)
        assert scoring.risk_score(breakdown) == 55
        assert scoring.risk_band(55) is RiskBand.HIGH

    def test_score_capped_at_100(self, catalog):
        row = make_row(sensitivity_label="TBD", external_sharing="maybe", authentication="OAuth",
                       write_actions="?", data_sources="Unknown Thing", description="")
        breakdown = scoring.score_breakdown(clean_agent_row(row, catalog, AS_OF), orphaned=True)
        assert sum(breakdown.values()) == 115
        assert scoring.risk_score(breakdown) == 100

    def test_breakdown_lists_every_factor(self, catalog):  # BR-17
        breakdown = scoring.score_breakdown(clean_agent_row(make_row(), catalog, AS_OF), orphaned=False)
        assert set(breakdown) == {"sensitivity", "external_sharing", "authentication", "write_actions",
                                  "connector_risk", "orphaned", "blank_description"}

    def test_no_connectors_scores_zero(self, catalog):
        agent = clean_agent_row(make_row(data_sources=""), catalog, AS_OF)
        assert scoring.score_breakdown(agent, orphaned=False)["connector_risk"] == 0

    def test_band_boundaries(self):
        assert [scoring.risk_band(s) for s in (0, 24, 25, 49, 50, 74, 75, 100)] == [
            RiskBand.LOW, RiskBand.LOW, RiskBand.MEDIUM, RiskBand.MEDIUM,
            RiskBand.HIGH, RiskBand.HIGH, RiskBand.CRITICAL, RiskBand.CRITICAL]


class TestBR18Notices:
    def _recipients(self, directory, stage, owner):
        status, _ = people.owner_status(owner, directory)
        return people.notice_recipients(stage, owner, status, directory, MAILBOX)

    def test_active_and_exempt_get_nothing(self, directory):
        for stage in (Stage.ACTIVE, Stage.EXEMPT, Stage.DATA_ISSUE):
            assert self._recipients(directory, stage, "owner@x.example") == []

    def test_notify_goes_to_owner(self, directory):
        assert self._recipients(directory, Stage.NOTIFY, "owner@x.example") == ["owner@x.example"]

    def test_warn_adds_manager(self, directory):
        assert self._recipients(directory, Stage.WARN, "owner@x.example") == [
            "boss@x.example", "owner@x.example"]

    def test_disable_adds_mailbox_sorted(self, directory):
        assert self._recipients(directory, Stage.RETIRE, "owner@x.example") == [
            MAILBOX, "boss@x.example", "owner@x.example"]

    def test_terminated_owner_routes_to_their_manager_then_managers_manager(self, directory):
        assert self._recipients(directory, Stage.WARN, "leaver@x.example") == [
            "boss@x.example", "chief@x.example"]

    def test_terminated_owner_with_unreachable_manager_falls_back_to_mailbox(self, directory):
        assert self._recipients(directory, Stage.WARN, "orphan-leaver@x.example") == [MAILBOX]

    def test_unknown_owner_notify_goes_to_mailbox(self, directory):
        assert self._recipients(directory, Stage.NOTIFY, "ghost@x.example") == [MAILBOX]

    def test_owner_on_leave_still_notified(self, directory):
        assert self._recipients(directory, Stage.NOTIFY, "onleave@x.example") == ["onleave@x.example"]


class TestBR19BR20Queue:
    def test_reasons(self):
        assert scoring.queue_reasons(RiskBand.CRITICAL, True, Stage.RETIRE) == [
            "RISK_CRITICAL", "ORPHANED", "STAGE_RETIRE"]
        assert scoring.queue_reasons(RiskBand.LOW, False, Stage.DATA_ISSUE) == ["STAGE_DATA_ISSUE"]
        assert scoring.queue_reasons(RiskBand.MEDIUM, False, Stage.WARN) == []

    def test_exempt_only_enters_on_risk_or_orphan(self):
        assert scoring.queue_reasons(RiskBand.LOW, False, Stage.EXEMPT) == []
        assert scoring.queue_reasons(RiskBand.HIGH, False, Stage.EXEMPT) == ["RISK_HIGH"]

    def test_order(self, catalog, directory, settings):
        def result(agent_id, label, used):
            # Highly Confidential (40) + external sharing (20) = 60, High band.
            sharing = "No" if label == "Public" else "Yes"
            row = make_row(agent_id=agent_id, sensitivity_label=label, last_used_date=used,
                           external_sharing=sharing, last_modified_date="", created_date="")
            return evaluate_agent(clean_agent_row(row, catalog, AS_OF), directory, None, settings)

        results = [
            result("AGT-B", "Public", "2026-01-01"),   # Low, but Retire -> queued
            result("AGT-C", "Highly Confidential", "2026-12-10"),
            result("AGT-A", "Highly Confidential", "2026-12-10"),  # same as C -> id order
            result("AGT-D", "Highly Confidential", ""),            # no days -> after A and C
            result("AGT-E", "Highly Confidential", "2026-06-01"),  # more days -> first in band
        ]
        queue = scoring.rank_queue(results)
        assert [r.agent.agent_id for r in queue] == ["AGT-E", "AGT-A", "AGT-C", "AGT-D", "AGT-B"]
        assert [r.queue_rank for r in queue] == [1, 2, 3, 4, 5]
