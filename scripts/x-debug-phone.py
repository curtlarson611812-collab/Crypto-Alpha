#!/usr/bin/env python3
import re, time
from pathlib import Path
from playwright.sync_api import sync_playwright

SHOT = Path("/data/state/knowledge/moltbook-scout/x-account")
PROFILE = Path("/data/moneytree-src/browser/x-scout-profile")

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(PROFILE),
        headless=True,
        viewport={"width": 1280, "height": 900},
        locale="en-US",
    )
    page = ctx.new_page()
    page.goto("https://x.com/i/flow/signup", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(3000)
    btn = page.get_by_role("button", name=re.compile(r"Continue with phone", re.I)).first
    btn.click(force=True)
    page.wait_for_timeout(4000)
    page.screenshot(path=str(SHOT / "phone-01.png"), full_page=True)
    print("url", page.url)
    print("body", re.sub(r"\s+", " ", page.locator("body").inner_text())[:1200])
    inputs = page.locator("input").evaluate_all("els => els.map(e => ({name:e.name,type:e.type,placeholder:e.placeholder,autocomplete:e.autocomplete}))")
    print("inputs", inputs)
    ctx.close()