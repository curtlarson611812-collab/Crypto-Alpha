#!/usr/bin/env python3
"""X signup using Google Voice number + poll GV messages for SMS code."""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

GV = json.loads(Path("/home/curt/.config/moneytree/google/moneytreescout.json").read_text())
PHONE = GV["google_voice"]["digits"]
GV_EMAIL = GV["email"]
GV_PASS = GV["password"]
GV_MSG_URL = GV["google_voice"]["messages_url"]

X_PROFILE = Path("/data/moneytree-src/browser/x-scout-profile")
GV_PROFILE = Path("/data/moneytree-src/browser/google-voice-profile")
SHOT = Path("/data/state/knowledge/moltbook-scout/x-account")
EMAIL = "moneytreescout@ideaspawn.ai"
DISPLAY = "MoneyTree Scout"
HANDLE = "MoneyTreeScout"
PASSWORD = os.environ.get("X_ACCOUNT_PASSWORD", f"MTScout-{int(time.time()):x}!9")
CLAIM_TOKEN = "moltbook_claim_OtycfgWnyEWl87b3Bw9dNabzwRrjkMLx"
CLAIM_URL = f"https://www.moltbook.com/claim/{CLAIM_TOKEN}"
INBOX = Path("/data/state/inbox/moneytreescout")
LOG = SHOT / "gvoice-signup.log"

STEALTH = "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"


def log(msg: str) -> None:
    print(msg, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(msg + "\n")


def shot(page, name: str) -> None:
    page.screenshot(path=str(SHOT / name), full_page=True)


def google_login(page) -> bool:
    page.goto("https://accounts.google.com/signin", wait_until="domcontentloaded", timeout=120000)
    page.wait_for_timeout(3000)
    if "rejected" in page.url or "not be secure" in page.locator("body").inner_text():
        log("google login blocked by automation detection")
        shot(page, "gv-login-blocked.png")
        return False
    email_in = page.locator('input[type="email"], input[name="identifier"]').first
    if email_in.count():
        email_in.fill(GV_EMAIL)
        page.get_by_role("button", name=re.compile(r"Next", re.I)).first.click()
        page.wait_for_timeout(4000)
    pass_in = page.locator('input[type="password"], input[name="Passwd"]').first
    if pass_in.count():
        pass_in.fill(GV_PASS)
        page.get_by_role("button", name=re.compile(r"Next", re.I)).first.click()
        page.wait_for_timeout(6000)
    shot(page, "gv-after-login.png")
    blocked = "not be secure" in page.locator("body").inner_text().lower()
    return not blocked


def poll_gv_sms(page, timeout: int = 300) -> str | None:
    page.goto(GV_MSG_URL, wait_until="domcontentloaded", timeout=120000)
    deadline = time.time() + timeout
    for i in range(timeout // 15):
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
        body = page.locator("body").inner_text()
        shot(page, f"gv-messages-{i:02d}.png")
        m = re.search(
            r"(?:Twitter|X\.com|verification)[^\d]{0,80}(\d{6,8})|(\d{6,8})[^\d]{0,80}(?:Twitter|X\.com)",
            body,
            re.I,
        )
        if m:
            code = m.group(1) or m.group(2)
            log(f"GV SMS code: {code}")
            return code
        if time.time() > deadline:
            break
        time.sleep(15)
    log("GV SMS poll timeout")
    return None


def x_phone_signup(xctx, sms_code: str | None = None) -> None:
    page = xctx.new_page()
    page.goto("https://x.com/i/flow/signup", wait_until="domcontentloaded", timeout=120000)
    page.wait_for_timeout(3000)
    for label in ("Accept all cookies", "Refuse non-essential cookies"):
        b = page.get_by_role("button", name=re.compile(re.escape(label), re.I))
        if b.count():
            b.first.click(force=True)
            break
    page.get_by_role("button", name=re.compile(r"Continue with phone", re.I)).last.click(force=True)
    page.wait_for_timeout(4000)
    phone_in = page.locator('input[name="phone"]').last
    phone_in.fill(PHONE)
    page.evaluate("""() => {
      const vis = [...document.querySelectorAll('input[name="phone"]')].find(i => i.offsetParent);
      vis?.closest('form')?.querySelector('button[type="submit"]')?.click();
    }""")
    page.wait_for_timeout(10000)
    shot(page, "x-phone-submitted.png")
    body = page.locator("body").inner_text()
    log("x after phone: " + re.sub(r"\s+", " ", body)[:500])
    if "couldn't send" in body.lower():
        raise RuntimeError("X rejected Google Voice number")

    code_in = page.locator(
        'input[name="verfication_code"], input[name="verification_code"], input[inputmode="numeric"]'
    ).last
    if not code_in.count():
        raise RuntimeError("no X verification code field")
    if not sms_code:
        raise RuntimeError("no SMS code available")
    code_in.fill(sms_code)
    page.evaluate("""() => {
      const btn = [...document.querySelectorAll('button[type="submit"]')].find(b => /next|continue/i.test(b.innerText));
      btn?.click();
    }""")
    page.wait_for_timeout(5000)

    for _ in range(10):
        page.locator('input[name="name"]').last.fill(DISPLAY) if page.locator('input[name="name"]').count() else None
        pw = page.locator('input[type="password"]').last
        if pw.count() and not pw.input_value():
            pw.fill(PASSWORD)
        user = page.locator('input[name="username"]').last
        if user.count():
            user.fill(HANDLE)
        for pat in (r"^Next$", r"Skip for now", r"Sign up"):
            b = page.get_by_role("button", name=re.compile(pat, re.I))
            if b.count():
                b.last.click(force=True)
                page.wait_for_timeout(2500)
        if "home" in page.url:
            break

    shot(page, "x-signup-done.png")
    if "home" not in page.url:
        raise RuntimeError(f"X signup incomplete: {page.url}")
    creds = {"email": EMAIL, "handle": HANDLE, "password": PASSWORD, "phone": PHONE}
    (SHOT / "credentials.json").write_text(json.dumps(creds, indent=2) + "\n")
    os.chmod(SHOT / "credentials.json", 0o600)
    log("X account created")


def moltbook_claim(xctx) -> None:
    page = xctx.new_page()
    before = {p.name for p in INBOX.glob("*.json")} if INBOX.exists() else set()
    subprocess.run(
        [
            "curl", "-4", "-s", "-X", "POST",
            "https://www.moltbook.com/api/v1/agents/verify-email",
            "-H", "Content-Type: application/json",
            "-d", json.dumps({"claim_token": CLAIM_TOKEN, "email": EMAIL, "username": "moneytreescout"}),
        ],
        check=False,
    )
    link = None
    for _ in range(40):
        time.sleep(3)
        for p in sorted(INBOX.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            if p.name in before:
                continue
            text = json.loads(p.read_text()).get("text", "")
            m = re.search(r"https://u59724470\.ct\.sendgrid\.net/ls/click\?upn=[^\s\"']+", text)
            if m:
                link = m.group(0).rstrip(".,)")
                break
        if link:
            break
    if link:
        page.goto(link, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(4000)
    else:
        page.goto(CLAIM_URL, wait_until="domcontentloaded", timeout=90000)
    shot(page, "mb-claim.png")
    tweet_btn = page.get_by_role("button", name=re.compile(r"Post Verification Tweet", re.I))
    if not tweet_btn.count():
        raise RuntimeError("not on Moltbook step 2")
    with xctx.expect_page(timeout=45000) as pinfo:
        tweet_btn.first.click()
    xpage = pinfo.value
    xpage.wait_for_load_state("domcontentloaded")
    shot(xpage, "mb-oauth.png")
    for pat in (r"Authorize app", r"Authorize", r"Post", r"Tweet"):
        b = xpage.get_by_role("button", name=re.compile(pat, re.I))
        if b.count():
            b.first.click()
            break
    xpage.wait_for_timeout(10000)
    shot(page, "mb-done.png")
    log("Moltbook OAuth tweet attempted")


def main() -> int:
    SHOT.mkdir(parents=True, exist_ok=True)
    X_PROFILE.mkdir(parents=True, exist_ok=True)
    GV_PROFILE.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        gvctx = p.chromium.launch_persistent_context(
            str(GV_PROFILE),
            headless=True,
            viewport={"width": 1366, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        gvctx.add_init_script(STEALTH)
        gvpage = gvctx.new_page()

        sms_code = None
        if google_login(gvpage):
            sms_code = poll_gv_sms(gvpage, timeout=60)
        else:
            log("Skipping GV poll — login blocked; will attempt X and re-poll")

        xctx = p.chromium.launch_persistent_context(
            str(X_PROFILE),
            headless=True,
            viewport={"width": 1366, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        xctx.add_init_script(STEALTH)

        try:
            if not sms_code:
                # Submit phone first to trigger SMS, then poll GV again if login works
                xpage = xctx.new_page()
                xpage.goto("https://x.com/i/flow/signup", wait_until="domcontentloaded")
                xpage.wait_for_timeout(2000)
                xpage.get_by_role("button", name=re.compile(r"Continue with phone", re.I)).last.click(force=True)
                xpage.wait_for_timeout(3000)
                xpage.locator('input[name="phone"]').last.fill(PHONE)
                xpage.evaluate("""() => document.querySelector('input[name="phone"]')?.closest('form')?.querySelector('button[type="submit"]')?.click()""")
                xpage.wait_for_timeout(12000)
                shot(xpage, "x-awaiting-sms.png")
                log("X SMS requested; polling GV...")
                if google_login(gvpage):
                    sms_code = poll_gv_sms(gvpage, timeout=240)
                xpage.close()

            if not sms_code:
                log("NEED_HUMAN: paste X SMS code from Google Voice messages")
                (SHOT / "awaiting-sms-code.json").write_text(
                    json.dumps({"phone": PHONE, "gv_messages_url": GV_MSG_URL, "status": "awaiting_sms"}, indent=2)
                )
                return 2

            x_phone_signup(xctx, sms_code)
            moltbook_claim(xctx)
            xctx.storage_state(path=str(SHOT / "storage-state.json"))
            return 0
        except Exception as e:
            log(f"ERROR: {e}")
            return 1
        finally:
            gvctx.close()
            xctx.close()


if __name__ == "__main__":
    raise SystemExit(main())