#!/usr/bin/env python3
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

SHOT = Path("/data/state/knowledge/moltbook-scout/x-account")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width":1280,"height":900}, locale="en-US")
    page = ctx.new_page()
    for url in ["https://www.textnow.com/signup", "https://www.textnow.com/login"]:
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(5000)
        name = url.split("/")[-1]
        page.screenshot(path=str(SHOT/f"textnow-{name}.png"), full_page=True)
        print(url, re.sub(r"\s+"," ", page.locator("body").inner_text())[:900])
    ctx.close(); browser.close()