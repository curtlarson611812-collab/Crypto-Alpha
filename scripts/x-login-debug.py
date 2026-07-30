#!/usr/bin/env python3
import json, re
from pathlib import Path
from playwright.sync_api import sync_playwright

X = json.loads(Path("/home/curt/.config/moneytree/x/moneytreescout.json").read_text())
PROFILE = Path("/data/moneytree-src/browser/x-scout-profile")
SHOT = Path("/data/state/knowledge/moltbook-scout/claim-screenshots")

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(PROFILE), headless=True, viewport={"width":1366,"height":900})
    page = ctx.new_page()
    page.goto("https://x.com/i/flow/login", wait_until="domcontentloaded", timeout=120000)
    page.wait_for_timeout(4000)
    page.screenshot(path=str(SHOT/"xdbg-01.png"), full_page=True)
    print("url", page.url)
    print("body", re.sub(r"\s+"," ", page.locator("body").inner_text())[:800])
    inputs = page.locator("input").evaluate_all("els => els.map(e=>({name:e.name,type:e.type,autocomplete:e.autocomplete,placeholder:e.placeholder,visible:e.offsetParent!==null}))")
    print("inputs", inputs)
    buttons = page.locator("button").evaluate_all("els => els.map(e=>({t:(e.innerText||'').trim(),visible:e.offsetParent!==null,disabled:e.disabled}))")
    print("buttons", [b for b in buttons if b['t']][:15])
    user = page.locator('input[autocomplete="username"], input[name="text"]').first
    if user.count():
        user.fill(X["handle"])
        page.wait_for_timeout(1000)
        page.screenshot(path=str(SHOT/"xdbg-02-user.png"), full_page=True)
        page.get_by_role("button", name=re.compile(r"Next", re.I)).first.click(force=True)
        page.wait_for_timeout(5000)
        page.screenshot(path=str(SHOT/"xdbg-03-after-user.png"), full_page=True)
        print("after user", re.sub(r"\s+"," ", page.locator("body").inner_text())[:800])
        print("inputs2", page.locator("input").evaluate_all("els => els.map(e=>({name:e.name,type:e.type,autocomplete:e.autocomplete,visible:e.offsetParent!==null}))"))
    pass_in = page.locator('input[type="password"]').first
    if pass_in.count():
        pass_in.fill(X["password"])
        page.wait_for_timeout(1000)
        page.screenshot(path=str(SHOT/"xdbg-04-pass.png"), full_page=True)
        for sel in ['button[data-testid="LoginForm_Login_Button"]', 'button:has-text("Log in")', 'button:has-text("Next")']:
            b = page.locator(sel).first
            print(sel, b.count(), b.is_enabled() if b.count() else None)
            if b.count():
                b.click(force=True)
                break
        page.wait_for_timeout(8000)
        page.screenshot(path=str(SHOT/"xdbg-05-final.png"), full_page=True)
        print("final url", page.url)
        print("final", re.sub(r"\s+"," ", page.locator("body").inner_text())[:900])
    ctx.close()