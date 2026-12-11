"""Test recording with a browser-generated fake microphone, never the real mic."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
os.environ["PLAYWRIGHT_BROWSERS_PATH"]=str(ROOT/".cache/browsers")

with sync_playwright() as engine:
    browser=engine.chromium.launch(headless=True,args=["--use-fake-device-for-media-stream",
        "--use-fake-ui-for-media-stream",
        "--use-file-for-fake-audio-capture="+str(ROOT/"test-results/audio/synthetic-conversation.wav")])
    page=browser.new_page(permissions=["microphone"])
    page.goto("http://127.0.0.1:8501")
    page.get_by_text("Analyze a call",exact=True).click()
    record=page.get_by_test_id("stAudioInput")
    record.get_by_role("button",name="Record",exact=True).click()
    page.wait_for_timeout(2500)
    record.get_by_role("button",name="Stop recording",exact=True).click()
    expect(record.locator("audio")).to_have_count(1,timeout=15000)
    assert page.get_by_test_id("stException").count()==0
    page.screenshot(path=str(ROOT/"test-results/recorded-fake-mic.png"),full_page=True)
    browser.close()
print("Browser recording passed using a fake microphone. The physical microphone was not used.")
