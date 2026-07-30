#!/usr/bin/env python3
import re
from playwright.sync_api import sync_playwright
from pathlib import Path
SHOT = Path("/data/state/knowledge/moltbook-scout/x-account")

sites = [
    "https://receive-smss.com/",
    "https://quackr.io/temporary-numbers/united-states",
    "https://www.receive-sms-online.info/",
    "https://sms24.me/en/countries/us",
]

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    for url in sites:
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(4000)
            body = page.locator("body").inner_text()
            nums = re.findall(r"\+1[\d\s\-()]{10,18}", body) or re.findall(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b", body)
            print(url, "status ok", "nums", nums[:8])
            page.screenshot(path=str(SHOT / f"sms-site-{sites.index(url)}.png"), full_page=False)
        except Exception as e:
            print(url, "ERR", e)
    browser.close()