"""BR-01 and BR-03 to BR-09: import and cleaning rules."""

from __future__ import annotations

from datetime import date

import pytest

from app.domain import cleaning
from tests.conftest import AS_OF, make_row


class TestBR01Normalising:
    def test_agent_id_trimmed_and_upper_cased(self):
        assert cleaning.normalise_agent_id(" agt-0042 ") == "AGT-0042"

    def test_email_trimmed_and_lower_cased(self):
        assert cleaning.normalise_email("  Jo.Bloggs@X.Example ") == "jo.bloggs@x.example"

    def test_every_value_trimmed(self, catalog):
        agent = cleaning.clean_agent_row(make_row(agent_name="  Padded  "), catalog, AS_OF)
        assert agent.agent_name == "Padded"


class TestBR03Dates:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("2026-11-15", date(2026, 11, 15)),
            ("2026-11-15T21:30", date(2026, 11, 15)),
            ("2026-11-15T21:30:00Z", date(2026, 11, 15)),
            ("2026-11-15T21:30:00-05:00", date(2026, 11, 16)),  # spec example: crosses midnight
            ("2026-11-16T01:00:00+05:30", date(2026, 11, 15)),  # positive offset goes back a day
            ("2026-11-15T23:59", date(2026, 11, 15)),  # no offset means UTC
            ("2026-11-15T21:30:00.123-05:00", date(2026, 11, 16)),  # fractional seconds accepted
            ("2026-11-15T23:59:59.999999Z", date(2026, 11, 15)),
        ],
    )
    def test_valid_formats_become_utc_dates(self, raw, expected):
        assert cleaning.parse_date_field(raw, "created_date", AS_OF) == (expected, None)

    @pytest.mark.parametrize(
        "raw", ["11/15/2026", "15-Nov-2026", "2026/11/15", "31/02/2026", "unknown", "2026-02-31",
                "2026-11-15T25:00", "2026-11-15 10:00", "2026-11-15T10:00.5Z", "2026-11-15T10:00:00.Z"],
    )
    def test_invalid_formats_are_blank_with_issue(self, raw):
        assert cleaning.parse_date_field(raw, "last_used_date", AS_OF) == (None, "INVALID_DATE:last_used_date")

    def test_blank_is_not_an_issue(self):
        assert cleaning.parse_date_field("  ", "last_used_date", AS_OF) == (None, None)


class TestBR04FutureDates:
    def test_day_after_as_of_is_future(self):
        assert cleaning.parse_date_field("2026-12-16", "last_used_date", AS_OF) == (
            None, "FUTURE_DATE:last_used_date")

    def test_as_of_date_itself_is_not_future(self):
        assert cleaning.parse_date_field("2026-12-15", "last_used_date", AS_OF) == (date(2026, 12, 15), None)

    def test_future_checked_after_utc_conversion(self):
        # 21:00 at -05:00 on the as-of date is 02:00 UTC the next day -> future.
        value, issue = cleaning.parse_date_field("2026-12-15T21:00:00-05:00", "last_used_date", AS_OF)
        assert (value, issue) == (None, "FUTURE_DATE:last_used_date")


class TestBR05Booleans:
    @pytest.mark.parametrize("raw", ["Y", "yes", "TRUE", "1", " Yes "])
    def test_yes_values(self, raw):
        assert cleaning.parse_bool(raw, "write_actions") == (True, None)

    @pytest.mark.parametrize("raw", ["N", "no", "False", "0"])
    def test_no_values(self, raw):
        assert cleaning.parse_bool(raw, "write_actions") == (False, None)

    @pytest.mark.parametrize("raw", ["", "maybe", "unknown", "2"])
    def test_anything_else_is_yes_with_issue(self, raw):
        assert cleaning.parse_bool(raw, "external_sharing") == (True, "INVALID_BOOLEAN:external_sharing")


class TestBR06Sensitivity:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [("Highly-Confidential", "highly confidential"), (" CONFIDENTIAL ", "confidential"),
         ("highly__confidential", "highly confidential"), ("Public", "public")],
    )
    def test_normalised_labels(self, raw, expected):
        assert cleaning.parse_sensitivity(raw) == (expected, None)

    @pytest.mark.parametrize("raw", ["", "TBD", "Secret", "Restricted"])
    def test_invalid_is_highly_confidential(self, raw):
        assert cleaning.parse_sensitivity(raw) == ("highly confidential", "INVALID_SENSITIVITY")


class TestBR07Authentication:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [("SSO", "sso"), ("service_account", "service account"), ("SERVICE ACCOUNT", "service account"),
         ("None", "none")],
    )
    def test_valid_methods(self, raw, expected):
        assert cleaning.parse_authentication(raw) == (expected, None)

    @pytest.mark.parametrize("raw", ["", "OAuth", "Anonymous"])
    def test_invalid_is_none(self, raw):
        assert cleaning.parse_authentication(raw) == ("none", "INVALID_AUTHENTICATION")


class TestBR08Credits:
    def test_digits_only(self):
        assert cleaning.parse_credits(" 1200 ") == (1200, None)

    @pytest.mark.parametrize("raw", ["1,200", "-50", "750.5", "n/a", "", "+5", "１２"])
    def test_invalid_is_zero(self, raw):
        assert cleaning.parse_credits(raw) == (0, "INVALID_CREDITS")


class TestBR09Connectors:
    def test_split_trim_dedupe_case_insensitive(self, catalog):
        uses, issues = cleaning.parse_connectors(" TEAMS ; teams;salesforce;;", catalog)
        assert [(u.name, u.risk_tier) for u in uses] == [("Teams", "Low"), ("Salesforce", "High")]
        assert issues == []

    def test_unknown_connector_logged_once_each_and_high(self, catalog):
        uses, issues = cleaning.parse_connectors("Legacy FTP;legacy ftp;Dropbox", catalog)
        assert issues == ["UNKNOWN_CONNECTOR", "UNKNOWN_CONNECTOR"]
        assert all(u.risk_tier == "High" and not u.in_catalog for u in uses)

    def test_highest_tier(self, catalog):
        uses, _ = cleaning.parse_connectors("Teams;SharePoint", catalog)
        assert cleaning.highest_tier(uses) == "Medium"
        assert cleaning.highest_tier([]) is None


def test_clean_row_collects_every_issue(catalog):
    row = make_row(created_date="unknown", external_sharing="maybe", allocated_credits="n/a",
                   sensitivity_label="TBD", data_sources="Teams;Mystery")
    agent = cleaning.clean_agent_row(row, catalog, AS_OF)
    assert agent.issues == ["INVALID_DATE:created_date", "INVALID_SENSITIVITY",
                            "INVALID_BOOLEAN:external_sharing", "UNKNOWN_CONNECTOR", "INVALID_CREDITS"]
