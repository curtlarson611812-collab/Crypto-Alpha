#!/usr/bin/env python3
from playwright.sync_api import sync_playwright
import re
from pathlib import Path

SHOT = Path("/data/state/knowledge/moltbook-scout/x-account")
EMAIL = "moneytreescout@ideaspawn.ai"

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(SHOT.parent.parent / "browser" / "x-scout-profile"),
        headless=True,
        viewport={"width": 1280, "height": 900},
    )
    page = ctx.new_page()
    page.goto("https://x.com/i/flow/signup", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(4000)
    page.screenshot(path=str(SHOT / "debug-01.png"), full_page=True)
    print("url", page.url)
    inputs = page.locator("input").evaluate_all("els => els.map(e => ({name:e.name,type:e.type,placeholder:e.placeholder,visible:e.offsetParent!==null,id:e.id,autocomplete:e.autocomplete}))")
    print("inputs", inputs)
    buttons = page.locator("button").evaluate_all("els => els.map(e => ({text:(e.innerText||'').trim(),visible:e.offsetParent!==null,disabled:e.disabled}))")
    print("buttons", [b for b in buttons if b['text']][:20])
    for sel in ['input[name="username_or_email"]', 'input[autocomplete="username webauthn"]', 'input[type="text"]']:
        loc = page.locator(sel)
        print(sel, loc.count())
    email_box = page.locator('input[name="username_or_email"]').first
    if email_box.count():
        email_box.fill(EMAIL)
        page.wait_for_timeout(1000)
        page.screenshot(path=str(SHOT / "debug-02-filled.png"), full_page=True)
        cont = page.locator('button:has-text("Continue")').filter(has_not_text="phone").filter(has_not_text="Apple").filter(has_not_text="Google")
        print("continue count", cont.count())
        for i in range(cont.count()):
            print(i, cont.nth(i).inner_text(), cont.nth(i).is_enabled())
        if cont.count():
            cont.first.click(force=True)
            page.wait_for_timeout(5000)
            page.screenshot(path=str(SHOT / "debug-03-after-continue.png"), full_page=True)
            print("after url", page.url)
            print("after body", re.sub(r"\s+", " ", page.locator("body").inner_text())[:800])
    ctx.close()