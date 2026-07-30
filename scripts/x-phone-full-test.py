#!/usr/bin/env python3
import re, time
from pathlib import Path
from playwright.sync_api import sync_playwright

SHOT = Path("/data/state/knowledge/moltbook-scout/x-account")
PROFILE = Path("/data/moneytree-src/browser/x-scout-profile")

def get_temp_number(page):
    for url, pat in [
        ("https://sms24.me/en/countries/us", r"\+1\d{10}"),
        ("https://quackr.io/temporary-numbers/united-states", r"\+1\d{10}"),
    ]:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4000)
        body = page.locator("body").inner_text()
        nums = re.findall(pat, body)
        if nums:
            phone = nums[0]
            digits = re.sub(r"\D", "", phone)[-10:]
            print(f"pick {phone} from {url}")
            link = page.locator(f"a:has-text('{digits}')").first
            if link.count():
                link.click()
                page.wait_for_timeout(3000)
            return digits, page
    raise RuntimeError("no temp SMS numbers")
    log = f"sms24 pick {phone}"
    print(log)
    link = page.locator(f"a:has-text('{digits}')").first
    if link.count():
        link.click()
        page.wait_for_timeout(3000)
    return digits, page

def poll_sms24(page, tries=24):
    for i in range(tries):
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(4000)
        body = page.locator("body").inner_text()
        m = re.search(r"(?:Twitter|X\.com|verification)[^\d]{0,80}(\d{6,8})|(\d{6,8})[^\d]{0,80}(?:Twitter|X\.com)", body, re.I)
        if m:
            code = m.group(1) or m.group(2)
            print("code", code)
            return code
        print(f"poll {i}: no code yet")
        time.sleep(10)
    return None

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(PROFILE), headless=True, viewport={"width":1280,"height":900})
    sms = ctx.new_page()
    digits, sms = get_temp_number(sms)
    page = ctx.new_page()
    page.goto("https://x.com/i/flow/signup", wait_until="domcontentloaded")
    page.wait_for_timeout(2500)
    for label in ("Accept all cookies", "Refuse non-essential cookies"):
        b = page.get_by_role("button", name=re.compile(re.escape(label), re.I))
        if b.count():
            b.first.click(force=True)
            break
    page.get_by_role("button", name=re.compile(r"Continue with phone", re.I)).first.click(force=True)
    page.wait_for_timeout(3000)
    phone_in = page.locator('input[name="phone"]').last
    phone_in.click()
    phone_in.fill(digits)
    page.wait_for_timeout(1000)
    phone_in.press("Enter")
    page.evaluate("""() => {
      const inputs = [...document.querySelectorAll('input[name=\"phone\"]')];
      const vis = inputs.find(i => i.offsetParent !== null) || inputs.at(-1);
      const form = vis?.closest('form');
      const btn = form?.querySelector('button[type=\"submit\"]') || [...document.querySelectorAll('button')].find(b => b.innerText.trim()==='Continue' && b.offsetParent);
      if (btn) btn.click();
    }""")
    print("submitted phone")
    page.wait_for_timeout(10000)
    page.screenshot(path=str(SHOT/"phone-submit.png"), full_page=True)
    print("after submit", re.sub(r"\s+"," ", page.locator("body").inner_text())[:1200])
    code_in = page.locator('input[name="verfication_code"], input[name="verification_code"], input[inputmode="numeric"]').first
    if code_in.count():
        code = poll_sms24(sms)
        if code:
            code_in.fill(code)
            page.locator('button:has-text("Continue")').filter(has_not_text="phone").first.click(force=True)
            page.wait_for_timeout(8000)
            page.screenshot(path=str(SHOT/"phone-verified.png"), full_page=True)
            print("verified body", re.sub(r"\s+"," ", page.locator("body").inner_text())[:1200])
    else:
        print("no code input - check screenshot")
    ctx.close()