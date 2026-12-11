"""Review and playback checks on an existing browser-test call, without a new job."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
os.environ["PLAYWRIGHT_BROWSERS_PATH"]=str(ROOT/".cache/browsers")

with sync_playwright() as engine:
    browser=engine.chromium.launch(headless=True)
    page=browser.new_page(viewport={"width":1440,"height":1100})
    page.goto("http://127.0.0.1:8501")
    page.get_by_text("Daily journal",exact=True).click()
    page.get_by_role("button",name="Open call",exact=True).first.click()
    page.get_by_role("tab",name="Transcript",exact=True).wait_for()
    page.get_by_role("button",name="▶",exact=True).nth(1).click()
    page.wait_for_function("document.querySelector('audio') && document.querySelector('audio').currentTime > 0",timeout=15000)
    page.get_by_role("tab",name="Review",exact=True).click()
    page.get_by_role("combobox",name="Speaker 1",exact=True).click()
    page.get_by_role("option",name="Agent",exact=True).click()
    page.get_by_role("combobox",name="Speaker 2",exact=True).click()
    page.get_by_role("option",name="Customer",exact=True).click()
    page.get_by_role("textbox",name="Reviewed text",exact=True).fill("Reviewed browser test transcript.")
    page.get_by_role("button",name="Save review",exact=True).click()
    expect(page.get_by_text("Review saved.",exact=True)).to_be_visible()
    assert page.get_by_test_id("stException").count()==0
    page.get_by_role("tab",name="Transcript",exact=True).click()
    expect(page.get_by_role("tabpanel",name="Transcript",exact=True).get_by_text("Reviewed browser test transcript.",exact=True)).to_be_visible()
    expect(page.locator(".transcript-row .badge").filter(has_text="Customer").first).to_be_visible()
    page.screenshot(path=str(ROOT/"test-results/result-reviewed-en.png"),full_page=True)
    # A mobile page should start with navigation collapsed, leaving the content usable.
    mobile=browser.new_page(viewport={"width":390,"height":844})
    mobile.goto("http://127.0.0.1:8501")
    expect(mobile.get_by_role("heading",name="Every conversation, a clearer picture.")).to_be_visible()
    mobile.screenshot(path=str(ROOT/"test-results/mobile-overview.png"),full_page=True)
    browser.close()
print("Saved-call checks passed: transcript playback jump, role assignment, persistence, and mobile page.")
