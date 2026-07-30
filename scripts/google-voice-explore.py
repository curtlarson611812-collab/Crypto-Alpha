#!/usr/bin/env python3
"""Explore Google Voice signup feasibility."""
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

SHOT = Path("/data/state/knowledge/moltbook-scout/x-account")

with sync_playwright() as p:
    ctx = p.chromium.launch(headless=True, viewport={"width":1280,"height":900})
    page = ctx.new_page()
    page.goto("https://voice.google.com/signup", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(5000)
    page.screenshot(path=str(SHOT/"gv-01.png"), full_page=True)
    print("url", page.url)
    print("body", re.sub(r"\s+"," ", page.locator("body").inner_text())[:1000])
    ctx.close()