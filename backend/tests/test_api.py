"""API tests: every endpoint through real Alembic migrations."""

from __future__ import annotations

import csv
import io
import json

from tests.conftest import DATA_DIR, SUMMARY_FILE, _upload


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_summary_404_before_import(client):
    assert client.get("/api/summary").status_code == 404


def test_import_counts(imported):
    assert imported["rows_in_file"] == 311
    assert imported["duplicate_rows_removed"] == 11
    assert imported["agents_in_register"] == 300


def test_summary_equals_committed_results_file(client, imported):
    assert client.get("/api/summary").json() == json.loads(SUMMARY_FILE.read_text(encoding="utf-8"))


def test_register_filters_search_sort_and_paging(client, imported):
    page = client.get("/api/agents", params={"page_size": 10}).json()
    assert page["total"] == 300 and len(page["items"]) == 10

    retire = client.get("/api/agents", params={"stage": "Retire", "page_size": 500}).json()
    assert retire["total"] == 58 and all(a["stage"] == "Retire" for a in retire["items"])

    top = client.get("/api/agents", params={"sort": "-risk_score", "page_size": 5}).json()["items"]
    assert [a["risk_score"] for a in top] == sorted((a["risk_score"] for a in top), reverse=True)

    found = client.get("/api/agents", params={"q": "agt-0092"}).json()
    assert [a["agent_id"] for a in found["items"]] == ["AGT-0092"]


def test_agent_detail_has_breakdown_issues_and_recipients(client, imported):
    detail = client.get("/api/agents/agt-0092").json()  # id lookup is normalised too
    assert detail["stage"] == "Data issue"
    assert "NO_USABLE_DATES" in detail["issues"]
    assert sum(detail["score_breakdown"].values()) >= detail["risk_score"]
    assert client.get("/api/agents/AGT-9999").status_code == 404


def test_review_queue_order_matches_summary(client, imported):
    queue = client.get("/api/review-queue").json()
    summary = client.get("/api/summary").json()
    assert len(queue) == summary["review_queue_size"]
    assert [item["agent"]["agent_id"] for item in queue[:10]] == summary["review_queue_top_10"]


def test_decision_rules_and_queue_effect(client, imported):
    first = client.get("/api/review-queue").json()[0]["agent"]["agent_id"]

    short = client.post(f"/api/agents/{first}/decision", json={"decision": "Keep", "reviewer": "Ana", "note": "ok"})
    assert short.status_code == 422  # BR-21: Keep needs >= 10 characters

    bad = client.post(f"/api/agents/{first}/decision", json={"decision": "Delete", "reviewer": "Ana"})
    assert bad.status_code == 422

    ok = client.post(f"/api/agents/{first}/decision",
                     json={"decision": "Keep", "reviewer": "Ana", "note": "Still used at quarter end"})
    assert ok.status_code == 201 and ok.json()["decision"] == "Keep"

    open_queue = [i["agent"]["agent_id"] for i in client.get("/api/review-queue").json()]
    assert first not in open_queue
    everything = client.get("/api/review-queue", params={"include_decided": True}).json()
    assert len(everything) == len(open_queue) + 1

    # Decisions never change the summary (BR-21).
    assert client.get("/api/summary").json() == json.loads(SUMMARY_FILE.read_text(encoding="utf-8"))


def test_reimport_keeps_decisions_for_agents_still_exported(client, imported):
    client.post("/api/agents/AGT-0092/decision", json={"decision": "Retire", "reviewer": "Bo"})
    rows = (DATA_DIR / "agents.csv").read_text(encoding="utf-8").splitlines()
    without_0092 = "\n".join(r for r in rows if not r.upper().startswith("AGT-0092,")).encode()

    outcome = client.post("/api/imports", files=_upload({"agents": without_0092})).json()
    assert outcome["decisions_dropped"] == 1 and outcome["decisions_kept"] >= 1
    assert client.get("/api/agents/AGT-0092").status_code == 404

    client.post("/api/imports", files=_upload())  # restore the full register for later tests


def test_import_rejects_malformed_file(client, imported):
    response = client.post("/api/imports", files=_upload({"connectors": b"name,tier\nTeams,Low\n"}))
    assert response.status_code == 422 and "missing columns" in response.json()["detail"]
    assert client.get("/api/summary").json()["agents_in_register"] == 300  # nothing was replaced


def test_export_csv(client, imported):
    response = client.get("/api/exports/register.csv")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 300 and rows[0]["agent_id"] == "AGT-0001"


def test_data_quality(client, imported):
    quality = client.get("/api/imports/latest").json()
    assert quality["duplicate_rows_removed"] == 11
    assert quality["exemption_issue_counts"] == {"EXEMPTION_UNKNOWN_AGENT": 1, "EXEMPTION_EXPIRED": 3}
    assert len(quality["exemptions"]) == 13


def test_request_id_header(client):
    assert client.get("/api/health", headers={"X-Request-ID": "abc"}).headers["X-Request-ID"] == "abc"
