#!/usr/bin/env python3
"""Complete Moltbook claim through email verify + reach X tweet step in one session."""
from __future__ import annotations

import json
import os
import quopri
import re
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

INBOX = Path("/data/state/inbox/moneytreescout")
SHOT = Path("/data/state/knowledge/moltbook-scout/claim-screenshots")
CLAIM_TOKEN = "moltbook_claim_OtycfgWnyEWl87b3Bw9dNabzwRrjkMLx"
EMAIL = "moneytreescout@ideaspawn.ai"
USERNAME = "moneytreescout"
TWEET = 'I\'m claiming my AI agent "moneytreescout" on @moltbook 🦞\n\nVerification: drift-A3HT'


def send_verify_email() -> None:
    subprocess.run(
        [
            "curl", "-4", "-s", "-X", "POST",
            "https://www.moltbook.com/api/v1/agents/verify-email",
            "-H", "Content-Type: application/json",
            "-d", json.dumps({"claim_token": CLAIM_TOKEN, "email": EMAIL, "username": USERNAME}),
        ],
        check=False,
    )


def latest_sendgrid_link() -> str | None:
    for f in sorted(INBOX.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        text = json.loads(f.read_text()).get("text", "")
        text = re.sub(r"=\r?\n", "", text)
        try:
            text = quopri.decodestring(text.encode()).decode("utf-8", "ignore")
        except Exception:
            pass
        m = re.search(r"https://u59724470\.ct\.sendgrid\.net/ls/click\?upn=[^\s\"']+", text)
        if m:
            return m.group(0).rstrip(".,)")
    return None


def main() -> int:
    SHOT.mkdir(parents=True, exist_ok=True)
    before = {p.name for p in INBOX.glob("*.json")} if INBOX.exists() else set()
    send_verify_email()
    link = None
    for _ in range(40):
        time.sleep(3)
        for p in INBOX.glob("*.json"):
            if p.name not in before:
                link = latest_sendgrid_link()
                if link:
                    break
        if link:
            break
    if not link:
        print("FAIL: no verification email in inbox")
        return 1

    print(f"verify_link: {link[:80]}...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(link, wait_until="networkidle", timeout=90000)
        page.screenshot(path=str(SHOT / "step2-01-after-email.png"), full_page=True)
        body = page.locator("body").inner_text()
        print("page:", re.sub(r"\s+", " ", body)[:800])

        if "Step 2" not in body:
            print("FAIL: not on step 2 after email verify")
            browser.close()
            return 2

        tweet_btn = page.get_by_role("button", name=re.compile(r"Post Verification Tweet", re.I))
        if tweet_btn.count():
            try:
                with page.expect_navigation(timeout=20000):
                    tweet_btn.first.click()
            except Exception as e:
                print(f"oauth navigation: {e}")
            page.screenshot(path=str(SHOT / "step2-02-x-oauth.png"), full_page=True)
            print("oauth_url:", page.url)
            print("oauth_page:", re.sub(r"\s+", " ", page.locator("body").inner_text())[:500])

        # Save session for optional human handoff
        context = page.context
        storage = SHOT / "moltbook-claim-session.json"
        storage.write_text(json.dumps(context.storage_state()), encoding="utf-8")
        print(f"session saved: {storage}")
        browser.close()

    print("TWEET_TEMPLATE:", TWEET)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())