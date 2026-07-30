#!/usr/bin/env python3
"""Test X phone signup with receive-smss number."""
import re, time
from pathlib import Path
from playwright.sync_api import sync_playwright

SHOT = Path("/data/state/knowledge/moltbook-scout/x-account")
PROFILE = Path("/data/moneytree-src/browser/x-scout-profile")

def get_phone(sms_page):
    sms_page.goto("https://receive-smss.com/", wait_until="domcontentloaded")
    sms_page.wait_for_timeout(3000)
    body = sms_page.locator("body").inner_text()
    nums = re.findall(r"\+1[\d\s\-()]{10,16}", body) or re.findall(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b", body)
    digits = re.sub(r"\D", "", nums[0])
    if len(digits)==11 and digits.startswith("1"): digits=digits[1:]
    return digits[-10:]

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(PROFILE), headless=True, viewport={"width":1280,"height":900})
    page = ctx.new_page()
    sms = ctx.new_page()
    phone = get_phone(sms)
    print("phone", phone)
    page.goto("https://x.com/i/flow/signup", wait_until="domcontentloaded")
    page.wait_for_timeout(2000)
    page.get_by_role("button", name=re.compile(r"Continue with phone", re.I)).first.click(force=True)
    page.wait_for_timeout(3000)
    page.locator('input[name="phone"]').fill(phone)
    page.wait_for_timeout(1000)
    page.screenshot(path=str(SHOT/"phone-02-filled.png"), full_page=True)
    page.locator('button:has-text("Continue")').filter(has_not_text="phone").first.click(force=True)
    page.wait_for_timeout(8000)
    page.screenshot(path=str(SHOT/"phone-03-after-submit.png"), full_page=True)
    print("url", page.url)
    print("body", re.sub(r"\s+", " ", page.locator("body").inner_text())[:1500])
    ctx.close()