#!/usr/bin/env python3
"""Login to X as MoneyTreeScout and complete Moltbook claim OAuth tweet."""
from __future__ import annotations

import json
import quopri
import re
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

X = json.loads(Path("/home/curt/.config/moneytree/x/moneytreescout.json").read_text())
CLAIM_TOKEN = "moltbook_claim_OtycfgWnyEWl87b3Bw9dNabzwRrjkMLx"
CLAIM_URL = f"https://www.moltbook.com/claim/{CLAIM_TOKEN}"
EMAIL = "moneytreescout@ideaspawn.ai"
USERNAME = "moneytreescout"
INBOX = Path("/data/state/inbox/moneytreescout")
X_PROFILE = Path("/data/moneytree-src/browser/x-scout-profile")
MB_PROFILE = Path("/data/moneytree-src/browser/moltbook-claim-profile")
SHOT = Path("/data/state/knowledge/moltbook-scout/claim-screenshots")
LOG = SHOT / "x-oauth-claim.log"

STEALTH = "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"


def log(msg: str) -> None:
    print(msg, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(msg + "\n")


def shot(page, name: str) -> None:
    page.screenshot(path=str(SHOT / name), full_page=True)


def poll_verify_link(before: set[str], timeout: int = 120) -> str | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        for p in sorted(INBOX.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            if p.name in before:
                continue
            text = json.loads(p.read_text()).get("text", "")
            text = re.sub(r"=\r?\n", "", text)
            try:
                text = quopri.decodestring(text.encode()).decode("utf-8", "ignore")
            except Exception:
                pass
            m = re.search(r"https://u59724470\.ct\.sendgrid\.net/ls/click\?upn=[^\s\"']+", text)
            if m:
                return m.group(0).rstrip(".,)")
            m = re.search(r"https://www\.moltbook\.com/[^\s\"']+", text)
            if m and ("verify" in m.group(0) or "claim" in m.group(0) or "magic" in m.group(0)):
                return m.group(0).rstrip(".,)")
        time.sleep(4)
    return None


def x_login(context) -> None:
    page = context.new_page()
    page.goto("https://x.com/i/flow/login", wait_until="domcontentloaded", timeout=120000)
    page.wait_for_timeout(3000)

    user_in = page.locator('input[name="username_or_email"]').last
    user_in.fill(X["handle"], force=True)
    page.wait_for_timeout(800)
    page.locator('button:has-text("Continue")').filter(has_not_text="phone").filter(has_not_text="Apple").last.click(force=True)
    page.wait_for_timeout(5000)

    for label in ("Accept all cookies", "Refuse non-essential cookies"):
        b = page.get_by_role("button", name=re.compile(re.escape(label), re.I))
        if b.count():
            b.first.click(force=True)
            break

    # unusual activity may ask for email/phone again
    alt = page.locator('input[name="username_or_email"], input[name="text"]').last
    if alt.count() and alt.is_visible() and not page.locator('input[type="password"]').last.input_value():
        if not alt.input_value():
            alt.fill(X["email"])
            page.locator('button:has-text("Next"), button:has-text("Continue")').last.click(force=True)
            page.wait_for_timeout(4000)

    pass_in = page.locator('input[type="password"]').last
    if pass_in.count():
        pass_in.fill(X["password"])
        for sel in (
            'button[data-testid="LoginForm_Login_Button"]',
            'button:has-text("Log in")',
            'button[type="submit"]:has-text("Log in")',
            'button:has-text("Next")',
        ):
            b = page.locator(sel).last
            if b.count():
                b.click(force=True)
                break
        page.wait_for_timeout(10000)

    shot(page, "x-login-result.png")
    url = page.url
    body = re.sub(r"\s+", " ", page.locator("body").inner_text())[:600]
    log(f"x login url={url} body={body}")
    if "home" not in url and "login" in url:
        raise RuntimeError("X login failed")
    page.close()


def moltbook_claim(context) -> None:
    page = context.new_page()
    before = {p.name for p in INBOX.glob("*.json")} if INBOX.exists() else set()
    subprocess.run(
        [
            "curl", "-4", "-s", "-X", "POST",
            "https://www.moltbook.com/api/v1/agents/verify-email",
            "-H", "Content-Type: application/json",
            "-d", json.dumps({"claim_token": CLAIM_TOKEN, "email": EMAIL, "username": USERNAME}),
        ],
        check=False,
    )
    link = poll_verify_link(before, timeout=90)
    if link:
        log(f"verify link: {link[:80]}...")
        page.goto(link, wait_until="domcontentloaded", timeout=120000)
        page.wait_for_timeout(5000)
    else:
        page.goto(CLAIM_URL, wait_until="domcontentloaded", timeout=120000)
        page.wait_for_timeout(3000)

    page.keyboard.press("Escape")
    shot(page, "mb-step.png")
    body = page.locator("body").inner_text()
    log("moltbook: " + re.sub(r"\s+", " ", body)[:700])

    if "Post Verification Tweet" not in body and "Step 2" not in body:
        # try magic link login for owner session
        subprocess.run(
            ["curl", "-4", "-s", "-X", "POST", "https://www.moltbook.com/api/v1/auth/magic-link",
             "-H", "Content-Type: application/json", "-d", json.dumps({"email": EMAIL})],
            check=False,
        )
        time.sleep(25)
        link2 = poll_verify_link(before, timeout=60)
        if link2:
            page.goto(link2, wait_until="domcontentloaded", timeout=120000)
            page.wait_for_timeout(4000)
            page.goto(CLAIM_URL, wait_until="domcontentloaded", timeout=120000)
            page.wait_for_timeout(4000)
        shot(page, "mb-step-retry.png")
        body = page.locator("body").inner_text()

    tweet_btn = page.get_by_role("button", name=re.compile(r"Post Verification Tweet", re.I))
    if not tweet_btn.count():
        raise RuntimeError("Post Verification Tweet button not found")

    popup = None
    try:
        with context.expect_page(timeout=60000) as pinfo:
            tweet_btn.first.click()
        popup = pinfo.value
    except Exception:
        tweet_btn.first.click()
        page.wait_for_timeout(5000)
        popup = page

    popup.wait_for_load_state("domcontentloaded")
    shot(popup, "x-oauth.png")
    log(f"oauth url: {popup.url}")
    oauth_body = popup.locator("body").inner_text()
    log("oauth: " + re.sub(r"\s+", " ", oauth_body)[:500])

    for pat in (r"Authorize app", r"Authorize", r"Post", r"Tweet", r"Allow"):
        b = popup.get_by_role("button", name=re.compile(pat, re.I))
        if b.count():
            b.first.click()
            log(f"clicked oauth: {pat}")
            break

    popup.wait_for_timeout(12000)
    page.wait_for_timeout(5000)
    shot(page, "mb-after-oauth.png")
    log("final moltbook: " + re.sub(r"\s+", " ", page.locator("body").inner_text())[:600])


def main() -> int:
    SHOT.mkdir(parents=True, exist_ok=True)
    X_PROFILE.mkdir(parents=True, exist_ok=True)
    MB_PROFILE.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        xctx = p.chromium.launch_persistent_context(
            str(X_PROFILE),
            headless=True,
            viewport={"width": 1366, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        xctx.add_init_script(STEALTH)
        try:
            x_login(xctx)
            xctx.storage_state(path=str(SHOT / "x-session.json"))
        except Exception as e:
            log(f"x login error: {e}")
            xctx.close()
            return 1

        mbctx = p.chromium.launch_persistent_context(
            str(MB_PROFILE),
            headless=True,
            viewport={"width": 1366, "height": 900},
        )
        # import X cookies into moltbook context for OAuth
        state = json.loads((SHOT / "x-session.json").read_text())
        mbctx.add_cookies(state.get("cookies", []))

        try:
            moltbook_claim(mbctx)
            mbctx.storage_state(path=str(SHOT / "mb-session.json"))
        except Exception as e:
            log(f"claim error: {e}")
            return 1
        finally:
            mbctx.close()
            xctx.close()

    api_key = json.loads(Path("/home/curt/.config/moltbook/credentials.json").read_text())["api_key"]
    status = subprocess.check_output(
        ["curl", "-4", "-s", "-H", f"Authorization: Bearer {api_key}", "https://www.moltbook.com/api/v1/agents/status"],
        text=True,
    )
    log(f"agent status: {status}")
    me = subprocess.check_output(
        ["curl", "-4", "-s", "-H", f"Authorization: Bearer {api_key}", "https://www.moltbook.com/api/v1/agents/me"],
        text=True,
    )
    log(f"agent me: {me[:400]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())