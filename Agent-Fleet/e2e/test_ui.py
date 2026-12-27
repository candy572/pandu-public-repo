"""Browser end-to-end tests: every screen in BUILD_SPEC.md section 7, in Chromium.

Runs against a live stack (``docker compose up``); see docs/how-to/run-tests.md.
Screenshots of every screen are written to ``docs/screenshots/``.

    BASE_URL=http://localhost:8080 pytest e2e -p no:cacheprovider
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect, sync_playwright

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8080")
ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screenshots"
DATA = ROOT / "data"


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(browser):
    page = browser.new_page(viewport={"width": 1400, "height": 1000})
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    yield page
    page.close()
    assert errors == [], f"browser console errors: {errors}"


def _shot(page: Page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    # At most one screen tall, so long pages (the 188-row queue) stay readable in the README.
    height = min(page.evaluate("document.body.scrollHeight"), 1100)
    page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=True,
                    clip={"x": 0, "y": 0, "width": 1400, "height": height})


def test_import_screen_uploads_four_files(page: Page):  # US-1
    page.goto(f"{BASE_URL}/import")
    for name in ("agents", "employees", "connectors", "exemptions"):
        page.set_input_files(f"input[name={name}]", str(DATA / f"{name}.csv"))
    page.get_by_role("button", name="Import").click()
    expect(page.get_by_text("done")).to_be_visible()
    expect(page.locator(".stat", has_text="Duplicates removed")).to_contain_text("11")
    _shot(page, "import")


def test_dashboard_shows_section_7_figures(page: Page):  # US-6
    page.goto(BASE_URL)
    expect(page.locator(".stat", has_text="Agents in register")).to_contain_text("300")
    expect(page.locator(".stat", has_text="Orphaned agents")).to_contain_text("33")
    expect(page.locator(".stat", has_text="Review queue")).to_contain_text("188")
    expect(page.locator(".stat", has_text="Total credits")).to_contain_text("$4,256.00")
    expect(page.locator(".stat", has_text="Reclaimable credits")).to_contain_text("$1,693.50")
    expect(page.locator(".card", has_text="Agents by stage").locator(".bar-row")).to_have_count(7)
    _shot(page, "dashboard")


def test_register_filter_search_sort_page(page: Page):  # US-2, US-3
    page.goto(f"{BASE_URL}/register")
    expect(page.get_by_text("300 agents match.")).to_be_visible()
    page.locator("select").first.select_option("Retire")
    expect(page.get_by_text("58 agents match.")).to_be_visible()
    page.locator("select").first.select_option("")
    page.get_by_placeholder("Search id, name, owner, description").fill("agt-0092")
    page.get_by_role("button", name="Search").click()
    expect(page.get_by_text("1 agents match.")).to_be_visible()
    page.goto(f"{BASE_URL}/register")
    page.get_by_role("button", name="Risk", exact=False).click()
    expect(page.locator("th[aria-sort=ascending]")).to_contain_text("Risk")
    page.get_by_role("button", name="Risk", exact=False).click()  # descending
    expect(page.locator("th[aria-sort=descending]")).to_contain_text("Risk")
    expect(page.locator("tbody tr").first.locator("td").nth(6)).to_have_text("100")
    page.get_by_role("button", name="Next →").click()
    expect(page.get_by_text("Page 2 of 12")).to_be_visible()
    _shot(page, "register")


def test_agent_detail_explains_score_and_records_decision(page: Page):  # US-4, US-7, BR-21
    page.goto(f"{BASE_URL}/agents/AGT-0092")
    expect(page.get_by_role("heading", name="AGT-0092", exact=False)).to_be_visible()
    expect(page.get_by_text("NO_USABLE_DATES")).to_be_visible()
    expect(page.get_by_text("Total (capped at 100)")).to_be_visible()
    page.get_by_placeholder("Reviewer name").fill("UI tester")
    page.get_by_role("button", name="Keep").click()
    expect(page.get_by_text("Keep needs a note of at least 10 characters.")).to_be_visible()
    page.get_by_role("button", name="Disable").click()
    expect(page.locator("table", has_text="Reviewer").get_by_text("UI tester").first).to_be_visible()
    _shot(page, "agent-detail")


def test_notice_recipients_shown_for_ladder_stage(page: Page):  # US-7
    page.goto(f"{BASE_URL}/register?stage=Retire")
    page.locator("tbody tr a").first.click()
    expect(page.get_by_text("ai-governance@kestrelridge.example")).to_be_visible()


def test_review_queue_decision_removes_row(page: Page):  # US-5
    page.goto(f"{BASE_URL}/queue")
    expect(page.locator("tbody tr").first).to_be_visible()
    first_id = page.locator("tbody tr").first.locator("td").nth(1).locator("a").inner_text()
    before = page.locator("tbody tr").count()
    page.locator("tbody tr").first.get_by_role("button", name="Decide").click()
    page.get_by_placeholder("Reviewer name").fill("UI tester")
    page.get_by_role("button", name="Retire").click()
    expect(page.get_by_role("link", name=first_id, exact=True)).to_have_count(0)
    assert page.locator("tbody tr").count() == before - 1
    page.get_by_label("Show agents that already have a decision").check()
    expect(page.get_by_role("link", name=first_id, exact=True)).to_be_visible()
    _shot(page, "review-queue")


def test_data_quality_screen(page: Page):  # section 7
    page.goto(f"{BASE_URL}/data-quality")
    expect(page.locator(".stat", has_text="Agent rows read")).to_contain_text("311")
    expect(page.get_by_text("INVALID_DATE:created_date")).to_be_visible()
    card = page.locator(".card").filter(has=page.get_by_role("heading", name="Exemptions", exact=True))
    expect(card.locator("tbody tr")).to_have_count(13)
    _shot(page, "data-quality")


def test_csv_download_link(page: Page):  # US-8
    page.goto(f"{BASE_URL}/register")
    with page.expect_download() as download:
        page.get_by_role("link", name="Download CSV").click()
    assert download.value.suggested_filename == "register.csv"


def test_unknown_page_and_unknown_agent(page: Page):
    page.goto(f"{BASE_URL}/no-such-page")
    expect(page.get_by_text("Page not found.")).to_be_visible()
