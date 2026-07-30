#!/usr/bin/env python3
"""Register 5sim account and capture payment options."""
import re, time, json
from pathlib import Path
from playwright.sync_api import sync_playwright

SHOT = Path("/data/state/knowledge/moltbook-scout/x-account")
EMAIL = "moneytreescout@ideaspawn.ai"
PASSWORD = "MT5sim-Scout!2026"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width":1280,"height":900})
    page = ctx.new_page()
    page.goto("https://5sim.net/signup", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(4000)
    page.screenshot(path=str(SHOT/"5sim-01-signup.png"), full_page=True)
    print("signup url", page.url)
    print("body", re.sub(r"\s+"," ", page.locator("body").inner_text())[:800])
    for sel, val in [
        ('input[type="email"], input[name="email"]', EMAIL),
        ('input[type="password"], input[name="password"]', PASSWORD),
    ]:
        loc = page.locator(sel).first
        if loc.count():
            loc.fill(val)
    chk = page.locator('input[type="checkbox"]').first
    if chk.count():
        chk.check(force=True)
    reg = page.get_by_role("button", name=re.compile(r"sign up|register|create", re.I))
    if reg.count():
        reg.first.click(force=True)
        page.wait_for_timeout(8000)
    page.screenshot(path=str(SHOT/"5sim-02-after.png"), full_page=True)
    print("after url", page.url)
    print("after body", re.sub(r"\s+"," ", page.locator("body").inner_text())[:1000])
    page.goto("https://5sim.net/payment", wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    page.screenshot(path=str(SHOT/"5sim-03-payment.png"), full_page=True)
    print("payment", re.sub(r"\s+"," ", page.locator("body").inner_text())[:1200])
    ctx.close()
    browser.close()