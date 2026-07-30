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
    page.wait_for_timeout(3000)
    page.locator('input[name="username_or_email"]').last.fill(X["handle"], force=True)
    page.evaluate("""(v) => {
      const i = [...document.querySelectorAll('input[name="username_or_email"]')].find(x => x.offsetParent) || document.querySelector('input[name="username_or_email"]');
      if (i) { i.value = v; i.dispatchEvent(new Event('input', {bubbles:true})); }
      const btn = [...document.querySelectorAll('button')].find(b => b.innerText.trim()==='Continue' && !/phone|Apple/i.test(b.innerText));
      btn?.click();
    }""", X["handle"])
    page.wait_for_timeout(6000)
    page.screenshot(path=str(SHOT/"xdbg2-01.png"), full_page=True)
    print("step1", page.url, re.sub(r"\s+"," ", page.locator("body").inner_text())[:600])
    pass_in = page.locator('input[type="password"]').last
    if pass_in.count():
        pass_in.fill(X["password"], force=True)
        page.evaluate("""() => {
          const btn = document.querySelector('button[data-testid="LoginForm_Login_Button"]') || [...document.querySelectorAll('button')].find(b => /log in/i.test(b.innerText));
          btn?.click();
        }""")
        page.wait_for_timeout(10000)
    page.screenshot(path=str(SHOT/"xdbg2-02.png"), full_page=True)
    print("final", page.url, re.sub(r"\s+"," ", page.locator("body").inner_text())[:900])
    ctx.close()