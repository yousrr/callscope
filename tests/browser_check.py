"""Browser regression on a separate test database. No microphone is used."""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(ROOT/".cache/browsers")


def check(page):
    assert page.get_by_test_id("stException").count()==0, "Streamlit displayed an exception"


with sync_playwright() as engine:
    browser = engine.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width":1440,"height":1000},accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on("pageerror",lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:8501")
    expect(page.get_by_role("heading",name="Every conversation, a clearer picture.")).to_be_visible()
    page.screenshot(path=str(ROOT/"test-results/overview-en.png"),full_page=True)
    page.get_by_text("Analyze a call",exact=True).click()
    page.get_by_role("tab",name="Import a file",exact=True).click()
    page.locator('input[type="file"]').set_input_files(ROOT/"test-results/audio/synthetic-conversation.wav")
    page.get_by_role("textbox",name="Call title",exact=True).fill("Synthetic client demo · browser test")
    page.get_by_role("textbox",name="Call title",exact=True).press("Enter")
    page.get_by_text("The participants agreed to this recording and analysis.",exact=True).click()
    page.screenshot(path=str(ROOT/"test-results/analyze-en.png"),full_page=True)
    page.get_by_role("button",name="Analyze recording",exact=True).click()
    expect(page.get_by_role("heading",name="Synthetic client demo · browser test",exact=True)).to_be_visible(timeout=30000)
    expect(page.get_by_role("tab",name="Transcript",exact=True)).to_be_visible(timeout=180000)
    check(page)
    page.screenshot(path=str(ROOT/"test-results/result-en.png"),full_page=True)
    page.get_by_role("tab",name="Review",exact=True).click()
    page.get_by_role("textbox",name="Review notes",exact=True).fill("Reviewed during automated synthetic browser test.")
    page.get_by_role("button",name="Save review",exact=True).click()
    expect(page.get_by_text("Review saved.",exact=True)).to_be_visible()
    check(page)
    page.get_by_role("tab",name="Export",exact=True).click()
    with page.expect_download() as pending:
        page.get_by_role("button",name="Printable report · HTML",exact=True).click()
    download = pending.value
    download.save_as(ROOT/"test-results/browser-report.html")
    assert "Synthetic client demo" in (ROOT/"test-results/browser-report.html").read_text(encoding="utf-8")
    page.get_by_role("button",name="← Back to journal",exact=True).click()
    expect(page.get_by_role("heading",name="A journal of every conversation.")).to_be_visible()
    page.get_by_role("textbox",name="Search titles or transcripts",exact=True).fill("this will not match any call")
    page.get_by_role("textbox",name="Search titles or transcripts",exact=True).press("Enter")
    expect(page.get_by_text("No calls match these filters.",exact=True)).to_be_visible()
    page.get_by_role("textbox",name="Search titles or transcripts",exact=True).fill("")
    page.get_by_role("textbox",name="Search titles or transcripts",exact=True).press("Enter")
    page.screenshot(path=str(ROOT/"test-results/journal-en.png"),full_page=True)
    page.get_by_role("combobox",name="Interface language",exact=True).click()
    page.get_by_role("option",name="Français",exact=True).click()
    expect(page.get_by_role("heading",name="Un journal pour chaque conversation.")).to_be_visible()
    check(page)
    page.screenshot(path=str(ROOT/"test-results/journal-fr.png"),full_page=True)
    page.get_by_text("Paramètres",exact=True).click()
    expect(page.get_by_role("heading",name="Une configuration simple. Une analyse locale.")).to_be_visible()
    check(page)
    page.set_viewport_size({"width":390,"height":844})
    page.screenshot(path=str(ROOT/"test-results/mobile-settings-fr.png"),full_page=True)
    assert not errors, errors
    browser.close()
print("Browser flow passed: upload, GPU job, result, saved review, export, journal search, French, mobile.")
