"""Hostile API tests: bad input, boundaries, abuse and spec cross-checks.

Each test names the spec item it attacks (US-x, BR-xx, section) so a failure
points straight at the requirement.
"""

from __future__ import annotations

import csv
import io
import os
import threading

import pytest

from app.config import get_settings
from tests.conftest import DATA_DIR, _upload

BAND_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
LADDER = ("Notify", "Warn", "Disable", "Retire")


def _all_agents(client, **params):
    return client.get("/api/agents", params={"page_size": 500, **params}).json()["items"]


# ------------------------------------------------------------ US-3 filters
@pytest.mark.parametrize(
    "params",
    [{"stage": "Bogus"}, {"risk_band": "extreme"}, {"owner_status": "Gone"}, {"sort": "password"},
     {"sort": "--risk_score"}, {"page": 0}, {"page": 2**63}, {"page": 10_001},
     {"page_size": 0}, {"page_size": 501}, {"q": "x" * 201}, {"q": "a\x00b"}],
)
def test_register_rejects_invalid_query_values(client, imported, params):
    assert client.get("/api/agents", params=params).status_code == 422


def test_register_page_past_the_end_is_empty_not_an_error(client, imported):
    body = client.get("/api/agents", params={"page": 99, "page_size": 50}).json()
    assert body["items"] == [] and body["total"] == 300


def test_register_paging_covers_every_agent_once(client, imported):
    seen = []
    for page in range(1, 8):
        items = client.get("/api/agents", params={"page": page, "page_size": 50}).json()["items"]
        seen += [a["agent_id"] for a in items]
    assert len(seen) == len(set(seen)) == 300


def test_register_filters_combine_and_counts_match_summary(client, imported):
    summary = client.get("/api/summary").json()
    for stage, count in summary["stage_counts"].items():
        assert client.get("/api/agents", params={"stage": stage}).json()["total"] == count
    for band, count in summary["risk_band_counts"].items():
        assert client.get("/api/agents", params={"risk_band": band}).json()["total"] == count
    orphaned = sum(client.get("/api/agents", params={"owner_status": s}).json()["total"]
                   for s in ("Terminated", "Unknown"))
    assert orphaned == summary["orphaned_agents"]
    both = _all_agents(client, risk_band="High", environment="Production")
    assert both and all(a["risk_band"] == "High" and a["environment"] == "Production" for a in both)
    assert client.get("/api/agents", params={"in_queue": True}).json()["total"] == summary["review_queue_size"]


def test_search_is_case_insensitive_over_name_owner_and_description(client, imported):
    any_agent = _all_agents(client)[0]
    for term in (any_agent["agent_name"].upper(), any_agent["owner_email"].split("@")[0].upper()):
        ids = [a["agent_id"] for a in _all_agents(client, q=term)]
        assert any_agent["agent_id"] in ids
    assert client.get("/api/agents", params={"q": "%"}).json()["total"] == 0  # LIKE wildcards are literal
    assert client.get("/api/agents", params={"q": "_"}).json()["total"] == 0
    assert client.get("/api/agents", params={"q": "zz-no-such-agent-zz"}).json()["total"] == 0


@pytest.mark.parametrize("column", ["risk_score", "days_inactive", "agent_name", "allocated_credits"])
def test_sorting_both_directions_with_nulls_last(client, imported, column):
    for sort, reverse in ((column, False), (f"-{column}", True)):
        values = [a[column] for a in _all_agents(client, sort=sort) if column in a]
        present = [v for v in values if v is not None]
        assert present == sorted(present, reverse=reverse)
        assert values[len(present):] == [None] * (len(values) - len(present))  # nulls at the end


# ------------------------------------------------------------ US-4 / US-7 detail
def test_every_agent_detail_is_explainable_and_consistent(client, imported):
    for item in _all_agents(client):
        a = client.get(f"/api/agents/{item['agent_id']}").json()
        assert min(sum(a["score_breakdown"].values()), 100) == a["risk_score"]  # BR-16/17
        assert (a["notice_recipients"] != []) == (a["stage"] in LADDER)  # BR-18
        assert a["notice_recipients"] == sorted(set(a["notice_recipients"]))
        assert all(r == r.lower() for r in a["notice_recipients"])
        if a["stage"] in ("Disable", "Retire"):
            assert "ai-governance@kestrelridge.example" in a["notice_recipients"]
        assert a["orphaned"] == (a["owner_status"] != "Active")
        assert (a["queue_rank"] is not None) == bool(a["queue_reasons"])


def test_agent_with_valid_and_expired_exemption(client, imported):
    a = client.get("/api/agents/AGT-0021").json()
    statuses = sorted(e["status"] for e in a["exemptions"])
    assert statuses == ["EXEMPTION_EXPIRED", "VALID"] and a["exemption_id"] == "EXM-001"


def test_agent_id_lookup_tolerates_case_and_spaces(client, imported):
    assert client.get("/api/agents/%20agt-0001%20").json()["agent_id"] == "AGT-0001"


# ------------------------------------------------------------ BR-19 / BR-20 queue
def test_queue_membership_and_full_order(client, imported):
    queue = client.get("/api/review-queue", params={"include_decided": True}).json()
    for item in queue:
        a = item["agent"]
        assert (a["risk_band"] in ("High", "Critical") or a["orphaned"]
                or a["stage"] in ("Disable", "Retire", "Data issue"))
    keys = [(BAND_ORDER[i["agent"]["risk_band"]], -i["agent"]["risk_score"],
             i["agent"]["days_inactive"] is None, -(i["agent"]["days_inactive"] or 0), i["agent"]["agent_id"])
            for i in queue]
    assert keys == sorted(keys)
    assert [i["rank"] for i in queue] == list(range(1, len(queue) + 1))
    not_queued = _all_agents(client, in_queue=False)
    assert all(a["risk_band"] in ("Low", "Medium") and not a["orphaned"] for a in not_queued)


# ------------------------------------------------------------ BR-21 decisions
@pytest.mark.parametrize(
    ("body", "code"),
    [({"decision": "Keep", "reviewer": "Ana", "note": "  123456789  "}, 422),  # 9 chars after trim
     ({"decision": "Keep", "reviewer": "Ana", "note": "1234567890"}, 201),  # exactly 10
     ({"decision": "Disable", "reviewer": "Ana"}, 201),  # note optional
     ({"decision": "Retire", "reviewer": "   "}, 422),  # blank reviewer
     ({"decision": "keep", "reviewer": "Ana", "note": "long enough note"}, 422),  # case-sensitive enum
     ({"reviewer": "Ana"}, 422),
     ({"decision": "Retire", "reviewer": "A" * 256}, 422)],
)
def test_decision_validation(client, imported, body, code):
    assert client.post("/api/agents/AGT-0003/decision", json=body).status_code == code


def test_nul_characters_are_rejected_not_a_server_error(client, imported):
    # Found by Schemathesis: PostgreSQL text cannot hold NUL, which used to raise a 500.
    body = {"decision": "Retire", "reviewer": "a\x00b"}
    assert client.post("/api/agents/AGT-0003/decision", json=body).status_code == 422
    bad_note = {**body, "reviewer": "ok", "note": "\x00"}
    assert client.post("/api/agents/AGT-0003/decision", json=bad_note).status_code == 422
    assert client.get("/api/agents/AGT%000001").status_code == 422


def test_nul_characters_in_csv_are_dropped_and_import_succeeds(client, imported):
    poisoned = (DATA_DIR / "agents.csv").read_bytes().replace(b"Pricing Finder", b"Pricing\x00 Finder", 1)
    try:
        assert client.post("/api/imports", files=_upload({"agents": poisoned})).status_code == 201
        assert client.get("/api/agents", params={"q": "Pricing Finder"}).json()["total"] >= 1
    finally:
        client.post("/api/imports", files=_upload())  # restore


def test_decision_on_unknown_agent_is_404(client, imported):
    assert client.post("/api/agents/AGT-9999/decision", json={"decision": "Retire", "reviewer": "x"}).status_code == 404


def test_latest_decision_wins_and_history_is_kept(client, imported):
    for decision in ("Disable", "Retire"):
        client.post("/api/agents/AGT-0004/decision", json={"decision": decision, "reviewer": "Ana"})
    a = client.get("/api/agents/AGT-0004").json()
    assert a["current_decision"]["decision"] == "Retire"
    assert [d["decision"] for d in a["decision_history"][:2]] == ["Retire", "Disable"]


# ------------------------------------------------------------ US-1 import abuse
def test_import_missing_file_is_422(client, imported):
    files = _upload()
    files.pop("exemptions")
    assert client.post("/api/imports", files=files).status_code == 422


def test_import_non_utf8_is_422_and_changes_nothing(client, imported):
    response = client.post("/api/imports", files=_upload({"employees": "émployé".encode("latin-1") + b"\xff"}))
    assert response.status_code == 422
    assert client.get("/api/summary").json()["agents_in_register"] == 300


def test_import_oversized_file_is_413(client, imported):
    client.app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(update={"max_upload_mb": 1})
    try:
        big = (DATA_DIR / "agents.csv").read_bytes() + b"x" * (1024 * 1024 + 10)
        assert client.post("/api/imports", files=_upload({"agents": big})).status_code == 413
    finally:
        client.app.dependency_overrides.clear()


def test_header_only_agents_file_gives_empty_register(client, imported):
    header = (DATA_DIR / "agents.csv").read_text(encoding="utf-8").splitlines()[0].encode()
    try:
        assert client.post("/api/imports", files=_upload({"agents": header})).status_code == 201
        summary = client.get("/api/summary").json()
        assert summary["agents_in_register"] == 0 and summary["average_risk_score"] == 0.0
        # 13 exemptions - 3 with a past date = 10 date-valid ones, all now for unknown agents.
        assert summary["exemption_issue_counts"] == {"EXEMPTION_UNKNOWN_AGENT": 10, "EXEMPTION_EXPIRED": 3}
    finally:
        assert client.post("/api/imports", files=_upload()).status_code == 201  # restore


@pytest.mark.skipif("postgresql" not in os.environ.get("TEST_DATABASE_URL", ""), reason="needs PostgreSQL")
def test_concurrent_imports_do_not_collide(client, imported):
    codes = []
    threads = [threading.Thread(target=lambda: codes.append(client.post("/api/imports", files=_upload()).status_code))
               for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert codes == [201, 201, 201]
    assert client.get("/api/summary").json()["agents_in_register"] == 300


# ------------------------------------------------------------ US-6 / US-8 / section 7
def test_dashboard_has_total_and_reclaimable_dollars(client, imported):
    body = client.get("/api/dashboard").json()
    assert body["total_allocated_usd"] == round(body["summary"]["total_allocated_credits"] * 0.01, 2)
    assert body["summary"] == client.get("/api/summary").json()


def test_export_has_one_row_per_agent_and_blocks_formula_injection(client, imported):
    rows = list(csv.DictReader(io.StringIO(client.get("/api/exports/register.csv").text)))
    assert len({r["agent_id"] for r in rows}) == len(rows) == 300
    poisoned = (DATA_DIR / "agents.csv").read_text(encoding="utf-8").replace(
        "Pricing Finder", "=HYPERLINK(\"http://evil\")", 1).encode()
    try:
        client.post("/api/imports", files=_upload({"agents": poisoned}))
        exported = client.get("/api/exports/register.csv").text
        assert "'=HYPERLINK" in exported and ",=HYPERLINK" not in exported
    finally:
        client.post("/api/imports", files=_upload())  # restore


def test_request_id_is_echoed_only_when_safe(client):
    assert client.get("/api/health", headers={"X-Request-ID": "abc-123"}).headers["X-Request-ID"] == "abc-123"
    forged = client.get("/api/health", headers={"X-Request-ID": "x status=200 path=/admin"}).headers["X-Request-ID"]
    assert forged != "x status=200 path=/admin" and len(forged) == 12


def test_api_sets_security_headers_without_nginx(client):
    headers = client.get("/api/health").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Cache-Control"] == "no-store"


def test_unknown_route_and_method(client):
    assert client.get("/api/nope").status_code == 404
    assert client.delete("/api/summary").status_code == 405
