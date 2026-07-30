#!/usr/bin/env python3
"""Attempt Google login + Voice signup; capture where human verification is required."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

CREDS = Path("/home/curt/.config/moneytree/google/moneytreescout.json")
PROFILE = Path("/data/moneytree-src/browser/google-voice-profile")
SHOT = Path("/data/state/knowledge/moltbook-scout/google-voice")
LOG = SHOT / "signup.log"

STEALTH = "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"


def log(msg: str) -> None:
    print(msg, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(msg + "\n")


def shot(page, name: str) -> None:
    page.screenshot(path=str(SHOT / name), full_page=True)


def body_snip(page, n: int = 500) -> str:
    return re.sub(r"\s+", " ", page.locator("body").inner_text())[:n]


def main() -> int:
    SHOT.mkdir(parents=True, exist_ok=True)
    PROFILE.mkdir(parents=True, exist_ok=True)
    creds = json.loads(CREDS.read_text(encoding="utf-8"))
    email = creds["email"]
    password = creds["password"]

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(PROFILE),
            headless=True,
            viewport={"width": 1366, "height": 900},
            locale="en-US",
            timezone_id="America/New_York",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            args=["--disable-blink-features=AutomationControlled"],
        )
        context.add_init_script(STEALTH)
        page = context.new_page()

        log("==> Google sign-in")
        page.goto("https://accounts.google.com/signin", wait_until="domcontentloaded", timeout=120000)
        page.wait_for_timeout(3000)
        shot(page, "01-signin.png")
        log(f"url={page.url} body={body_snip(page)}")

        email_in = page.locator('input[type="email"], input[name="identifier"]').first
        if email_in.count():
            email_in.fill(email)
            page.get_by_role("button", name=re.compile(r"Next", re.I)).first.click()
            page.wait_for_timeout(4000)
        shot(page, "02-after-email.png")
        log(f"after email: {body_snip(page)}")

        pass_in = page.locator('input[type="password"], input[name="Passwd"]').first
        if pass_in.count():
            pass_in.fill(password)
            page.get_by_role("button", name=re.compile(r"Next", re.I)).first.click()
            page.wait_for_timeout(6000)
        shot(page, "03-after-password.png")
        log(f"after password: url={page.url} body={body_snip(page, 800)}")

        # Recovery / challenge screens
        for i in range(6):
            text = page.locator("body").inner_text().lower()
            if any(x in text for x in ("verify", "phone", "confirm", "recovery", "2-step", "captcha", "unusual")):
                log(f"CHALLENGE detected step {i}: {body_snip(page, 700)}")
                shot(page, f"04-challenge-{i:02d}.png")
                break
            if "myaccount.google.com" in page.url or "voice.google.com" in page.url:
                break
            nxt = page.get_by_role("button", name=re.compile(r"Next|Continue|Not now|Skip", re.I))
            if nxt.count():
                nxt.first.click()
                page.wait_for_timeout(3000)

        log("==> Google Voice")
        page.goto("https://voice.google.com/", wait_until="domcontentloaded", timeout=120000)
        page.wait_for_timeout(5000)
        shot(page, "05-voice-landing.png")
        log(f"voice url={page.url} body={body_snip(page, 900)}")

        for label in ("Accept", "I agree", "Continue", "Get started", "Claim a number"):
            btn = page.get_by_role("button", name=re.compile(label, re.I))
            if btn.count():
                btn.first.click(force=True)
                page.wait_for_timeout(3000)
                log(f"clicked {label}")

        shot(page, "06-voice-final.png")
        final = body_snip(page, 1200)
        log(f"FINAL url={page.url}")
        log(f"FINAL body={final}")

        status = {
            "email": email,
            "final_url": page.url,
            "needs_human": any(
                x in final.lower()
                for x in (
                    "verify",
                    "phone",
                    "confirm it's you",
                    "identity",
                    "document",
                    "recovery",
                    "2-step",
                    "captcha",
                    "unusual",
                )
            ),
            "body_excerpt": final,
            "screenshots": str(SHOT),
            "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        (SHOT / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
        context.storage_state(path=str(SHOT / "storage-state.json"))

        if status["needs_human"]:
            log("RESULT: human verification likely required (phone/ID)")
            return 2
        log("RESULT: may have progressed without challenge")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())