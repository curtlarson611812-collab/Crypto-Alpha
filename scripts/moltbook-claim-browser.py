#!/usr/bin/env python3
"""Headless Moltbook claim — email step + inbox poll + API capture."""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

CLAIM_URL = os.environ.get(
    "CLAIM_URL",
    "https://www.moltbook.com/claim/moltbook_claim_OtycfgWnyEWl87b3Bw9dNabzwRrjkMLx",
)
EMAIL = os.environ.get("OWNER_EMAIL", "moneytreescout@ideaspawn.ai")
USERNAME = os.environ.get("OWNER_USERNAME", "moneytreescout")
INBOX_DIR = Path(os.environ.get("INBOX_DIR", "/data/state/inbox/moneytreescout"))
SHOT_DIR = Path(os.environ.get("SCREENSHOT_DIR", "/data/state/knowledge/moltbook-scout/claim-screenshots"))
SHOT_DIR.mkdir(parents=True, exist_ok=True)
LOG: list[str] = []
API_LOG: list[dict] = []


def log(msg: str) -> None:
    print(msg)
    LOG.append(msg)


def latest_verify_link() -> str | None:
    if not INBOX_DIR.exists():
        return None
    for f in sorted(INBOX_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        blob = f.read_text(encoding="utf-8")
        for m in re.finditer(r"https?://[^\s\"']+", blob, re.I):
            url = m.group(0).rstrip(".,)")
            if re.search(r"verify|confirm|setup|login|token|magic", url, re.I):
                if "moltbook_claim_" in url and "/claim/" in url:
                    continue
                return url
    return None


def poll_inbox(seconds: int = 180) -> str | None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        link = latest_verify_link()
        if link:
            return link
        time.sleep(5)
    return None


def wait_send_enabled(page, timeout_ms: int = 30000) -> bool:
    send = page.get_by_role("button", name=re.compile(r"Send Verification Email", re.I)).first
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        try:
            if send.is_enabled():
                return True
        except Exception:
            pass
        page.wait_for_timeout(250)
    return False


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        def on_request(req):
            if req.method == "POST" and "moltbook.com" in req.url:
                API_LOG.append({"url": req.url, "body": req.post_data})

        def on_response(resp):
            if "moltbook.com/api" in resp.url:
                API_LOG.append({"url": resp.url, "status": resp.status})

        page.on("request", on_request)
        page.on("response", on_response)

        try:
            log(f"open {CLAIM_URL}")
            page.goto(CLAIM_URL, wait_until="networkidle", timeout=60000)
            page.screenshot(path=str(SHOT_DIR / "01-claim-loaded.png"), full_page=True)

            # Close legal modal if open (do NOT click Learn more — it opens dialog)
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)
            for sel in (
                "button:has-text('I Agree')",
                "button:has-text('Accept')",
                "button:has-text('Close')",
                "[aria-label='Close']",
            ):
                btn = page.locator(sel).first
                if btn.count():
                    btn.click(force=True)
                    log(f"closed modal via {sel}")
                    page.wait_for_timeout(500)
                    break

            claim = page.locator("text=Claim Your AI Agent").locator("xpath=ancestor::div[contains(@class,'max-w')][1]")

            user = claim.locator('input[placeholder*="Username" i]').first
            if user.count():
                user.fill(USERNAME)
                log(f"filled username {USERNAME}")

            email = claim.locator('input[type="email"]').first
            email.click()
            email.fill("")
            email.type(EMAIL, delay=20)
            email.blur()
            log(f"typed claim email {EMAIL}")

            terms = claim.locator('input[type="checkbox"]').first
            if terms.count() and not terms.is_checked():
                claim.locator("text=By checking this box").first.click()
                log("accepted claim terms")

            page.screenshot(path=str(SHOT_DIR / "02-before-send.png"), full_page=True)

            if wait_send_enabled(page):
                page.get_by_role("button", name=re.compile(r"Send Verification Email", re.I)).first.click()
                log("clicked Send Verification Email")
            else:
                log("Send Verification Email never enabled")

            page.wait_for_timeout(8000)
            page.screenshot(path=str(SHOT_DIR / "03-after-send.png"), full_page=True)
            body = re.sub(r"\s+", " ", page.locator("body").inner_text())
            log("page after send: " + body[:700])

            log("polling inbox...")
            link = poll_inbox(180)
            if link:
                log(f"verify link: {link}")
                page.goto(link, wait_until="networkidle", timeout=60000)
                page.screenshot(path=str(SHOT_DIR / "04-after-verify-link.png"), full_page=True)
                log("post-verify: " + re.sub(r"\s+", " ", page.locator("body").inner_text())[:700])
            else:
                log("no verify link in inbox within 180s")

            page.screenshot(path=str(SHOT_DIR / "05-final.png"), full_page=True)
        except Exception as e:
            log(f"ERROR: {e}")
            page.screenshot(path=str(SHOT_DIR / "error.png"), full_page=True)
            return 1
        finally:
            (SHOT_DIR / "claim-browser.log").write_text("\n".join(LOG) + "\n", encoding="utf-8")
            (SHOT_DIR / "claim-api.json").write_text(json.dumps(API_LOG, indent=2), encoding="utf-8")
            browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())