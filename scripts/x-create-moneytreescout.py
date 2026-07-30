#!/usr/bin/env python3
"""Create @MoneyTreeScout on X via email verification + complete Moltbook claim."""
from __future__ import annotations

import json
import os
import quopri
import re
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

PROFILE = Path(os.environ.get("X_PROFILE_DIR", "/data/moneytree-src/browser/x-scout-profile"))
SHOT = Path(os.environ.get("SHOT_DIR", "/data/state/knowledge/moltbook-scout/x-account"))
INBOX = Path("/data/state/inbox/moneytreescout")
EMAIL = os.environ.get("OWNER_EMAIL", "moneytreescout@ideaspawn.ai")
DISPLAY_NAME = "MoneyTree Scout"
HANDLE = "MoneyTreeScout"
PASSWORD = os.environ.get("X_ACCOUNT_PASSWORD", f"MTScout-{int(time.time()):x}!9")
CLAIM_TOKEN = "moltbook_claim_OtycfgWnyEWl87b3Bw9dNabzwRrjkMLx"
CLAIM_URL = f"https://www.moltbook.com/claim/{CLAIM_TOKEN}"
MOLTBOOK_USER = "moneytreescout"

PROFILE.mkdir(parents=True, exist_ok=True)
SHOT.mkdir(parents=True, exist_ok=True)
LOG = SHOT / "create.log"


def log(msg: str) -> None:
    print(msg, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(msg + "\n")


def shot(page, name: str) -> None:
    page.screenshot(path=str(SHOT / name), full_page=True)


def accept_cookies(page) -> None:
    for label in ("Accept all cookies", "Refuse non-essential cookies"):
        btn = page.get_by_role("button", name=re.compile(re.escape(label), re.I))
        if btn.count():
            try:
                btn.first.click(force=True, timeout=5000)
            except Exception:
                page.evaluate(
                    """(t) => {
                      const b = [...document.querySelectorAll('button')].find(x => x.innerText.includes(t));
                      if (b) b.click();
                    }""",
                    label,
                )
            page.wait_for_timeout(1500)
            log(f"cookies: {label}")
            return


def click_if(page, pattern: str) -> bool:
    btn = page.get_by_role("button", name=re.compile(pattern, re.I))
    if btn.count() and btn.first.is_enabled():
        btn.first.click()
        page.wait_for_timeout(2500)
        log(f"clicked button: {pattern}")
        return True
    return False


def fill_first(page, selector: str, value: str) -> bool:
    loc = page.locator(selector).first
    if loc.count():
        loc.fill(value)
        log(f"filled {selector} -> {value[:30]}")
        return True
    return False


def inbox_before() -> set[str]:
    return {p.name for p in INBOX.glob("*.json")} if INBOX.exists() else set()


def poll_inbox_code(before: set[str], kind: str = "x", timeout: int = 180) -> str | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        for p in sorted(INBOX.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            if p.name in before:
                continue
            try:
                payload = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            subj = (payload.get("subject") or "").lower()
            frm = (payload.get("from") or "").lower()
            text = payload.get("text") or payload.get("html") or ""
            text = re.sub(r"=\r?\n", "", text)
            try:
                text = quopri.decodestring(text.encode()).decode("utf-8", "ignore")
            except Exception:
                pass
            blob = f"{subj}\n{text}"
            if kind == "x" and not any(x in frm or x in subj for x in ("twitter", "x.com", "x ")):
                if "twitter" not in blob.lower() and "x.com" not in blob.lower():
                    continue
            for pat in [
                r"verification code[:\s]+(\d{6,8})",
                r"(\d{6,8})\s+is your",
                r"code[:\s]+(\d{6,8})",
                r">\s*(\d{6,8})\s*<",
                r"\b(\d{6})\b",
            ]:
                m = re.search(pat, blob, re.I)
                if m:
                    log(f"inbox code from {p.name}: {m.group(1)}")
                    return m.group(1)
            m = re.search(r"https://twitter\.com/i/flow/[^\s\"']+", text)
            if m:
                log(f"inbox link from {p.name}")
                return m.group(0)
        time.sleep(5)
    return None


def poll_moltbook_link(before: set[str], timeout: int = 180) -> str | None:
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
            if m and "claim" in m.group(0):
                return m.group(0).rstrip(".,)")
        time.sleep(5)
    return None


def get_us_phone(page) -> str:
    page.goto("https://receive-smss.com/", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(3000)
    body = page.locator("body").inner_text()
    nums = re.findall(r"\+1[\d\s\-()]{10,16}", body) or re.findall(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b", body)
    if not nums:
        raise RuntimeError("no SMS number on receive-smss")
    digits = re.sub(r"\D", "", nums[0])
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    log(f"sms number: {digits}")
    return digits[-10:]


def poll_sms(page, phone: str) -> str | None:
    for i in range(20):
        page.goto("https://receive-smss.com/", wait_until="domcontentloaded", timeout=60000)
        link = page.locator(f"a:has-text('{phone}')").first
        if link.count():
            link.click()
            page.wait_for_timeout(4000)
        body = page.locator("body").inner_text()
        m = re.search(r"(?:Twitter|X\.com)[^\d]{0,60}(\d{6})|(\d{6})[^\d]{0,60}(?:Twitter|X\.com)", body, re.I)
        if m:
            code = m.group(1) or m.group(2)
            log(f"sms code: {code}")
            return code
        page.wait_for_timeout(10000)
    return None


def x_signup(context) -> None:
    page = context.new_page()
    log("==> X signup (email path)")
    page.goto("https://x.com/i/flow/signup", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(3000)
    shot(page, "x-01-start.png")

    # Email entry on landing modal (before cookie banner — modal mask blocks it)
    email_box = page.get_by_placeholder(re.compile(r"Email or username", re.I))
    if email_box.count():
        email_box.first.click()
        email_box.first.fill(EMAIL)
        page.wait_for_timeout(800)
        cont = page.get_by_role("button", name=re.compile(r"^Continue$", re.I))
        if cont.count():
            cont.first.click(force=True)
            page.wait_for_timeout(3000)
            log("email continue")
    else:
        click_if(page, r"Create account|Sign up")
        fill_first(page, 'input[name="email"], input[type="email"]', EMAIL)
    accept_cookies(page)

    shot(page, "x-02-after-email.png")
    before = inbox_before()

    for step in range(12):
        body = re.sub(r"\s+", " ", page.locator("body").inner_text())[:900]
        log(f"step {step}: {body[:220]}")
        shot(page, f"x-step-{step:02d}.png")

        if re.search(r"home|for you|what.s happening", body, re.I) and "signup" not in page.url:
            log("looks logged in")
            break

        fill_first(page, 'input[name="name"], input[autocomplete="name"]', DISPLAY_NAME)
        fill_first(page, 'input[name="email"], input[type="email"]', EMAIL)

        selects = page.locator("select")
        if selects.count() >= 3:
            selects.nth(0).select_option("6")
            selects.nth(1).select_option("15")
            selects.nth(2).select_option("1990")
            log("dob set")

        phone = page.locator('input[name="phone_number"], input[type="tel"]').first
        if phone.count() and not phone.input_value():
            sms = context.new_page()
            num = get_us_phone(sms)
            phone.fill(num)
            click_if(page, r"^Next$")
            page.wait_for_timeout(8000)
            code = poll_sms(sms, num)
            sms.close()
            if not code:
                raise RuntimeError("phone SMS timeout")
            fill_first(page, 'input[name="verfication_code"], input[name="verification_code"], input[inputmode="numeric"]', code)

        code_in = page.locator(
            'input[name="verfication_code"], input[name="verification_code"], input[inputmode="numeric"], input[autocomplete="one-time-code"]'
        ).first
        if code_in.count() and not code_in.input_value():
            got = poll_inbox_code(before, kind="x", timeout=120)
            if got and got.startswith("http"):
                page.goto(got, wait_until="domcontentloaded", timeout=90000)
                page.wait_for_timeout(3000)
            elif got:
                code_in.fill(got)

        fill_first(page, 'input[name="password"], input[type="password"]', PASSWORD)

        user = page.locator('input[name="username"]').first
        if user.count():
            user.fill(HANDLE)
            page.wait_for_timeout(1500)

        for pat in (r"^Next$", r"Sign up", r"Create your account", r"Skip for now"):
            if click_if(page, pat):
                break

        if page.url.startswith("https://x.com/home") or page.url.startswith("https://twitter.com/home"):
            break

    shot(page, "x-final.png")
    if "home" not in page.url and "MoneyTreeScout" not in page.content():
        raise RuntimeError(f"X signup incomplete; url={page.url}")

    creds = {
        "email": EMAIL,
        "handle": HANDLE,
        "password": PASSWORD,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "url": page.url,
    }
    out = SHOT / "credentials.json"
    out.write_text(json.dumps(creds, indent=2) + "\n", encoding="utf-8")
    os.chmod(out, 0o600)
    log("X account credentials saved")


def moltbook_claim(context) -> None:
    page = context.new_page()
    log("==> Moltbook claim")
    before = inbox_before()
    subprocess.run(
        [
            "curl", "-4", "-s", "-X", "POST",
            "https://www.moltbook.com/api/v1/agents/verify-email",
            "-H", "Content-Type: application/json",
            "-d", json.dumps({"claim_token": CLAIM_TOKEN, "email": EMAIL, "username": MOLTBOOK_USER}),
        ],
        check=False,
    )
    link = poll_moltbook_link(before, timeout=120)
    if link:
        page.goto(link, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(4000)
        log(f"opened verify link")
    else:
        page.goto(CLAIM_URL, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(3000)
        fill_first(page, 'input[type="email"]', EMAIL)
        fill_first(page, 'input[placeholder*="Username"]', MOLTBOOK_USER)
        chk = page.locator('input[type="checkbox"]').first
        if chk.count() and not chk.is_checked():
            chk.check()
        click_if(page, r"Send Verification Email")
        link = poll_moltbook_link(before, timeout=120)
        if link:
            page.goto(link, wait_until="domcontentloaded", timeout=90000)
            page.wait_for_timeout(4000)

    shot(page, "mb-claim.png")
    body = page.locator("body").inner_text()
    log("moltbook body: " + re.sub(r"\s+", " ", body)[:500])

    if "Step 2" not in body and "Post Verification Tweet" not in body:
        raise RuntimeError("Moltbook not on step 2")

    tweet_btn = page.get_by_role("button", name=re.compile(r"Post Verification Tweet", re.I))
    if not tweet_btn.count():
        raise RuntimeError("no Post Verification Tweet button")

    popup = None
    try:
        with context.expect_page(timeout=45000) as pinfo:
            tweet_btn.first.click()
        popup = pinfo.value
    except PWTimeout:
        tweet_btn.first.click()
        page.wait_for_timeout(5000)
        popup = page

    popup.wait_for_load_state("domcontentloaded")
    shot(popup, "mb-oauth.png")
    log("oauth url: " + popup.url)
    for pat in (r"Authorize app", r"Authorize", r"Post", r"Tweet", r"Allow"):
        if click_if(popup, pat):
            break
    popup.wait_for_timeout(10000)
    shot(page, "mb-after-oauth.png")

    # API status
    api_key = json.loads(Path("/home/curt/.config/moltbook/credentials.json").read_text())["api_key"]
    status = subprocess.check_output(
        ["curl", "-4", "-s", "-H", f"Authorization: Bearer {api_key}", "https://www.moltbook.com/api/v1/agents/me"],
        text=True,
    )
    log("agent status: " + status[:300])


def main() -> int:
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(PROFILE),
            headless=True,
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="en-US",
        )
        try:
            x_signup(context)
            moltbook_claim(context)
            context.storage_state(path=str(SHOT / "storage-state.json"))
            log("DONE")
            return 0
        except Exception as e:
            log(f"ERROR: {e}")
            shot(context.pages[-1] if context.pages else context.new_page(), "error.png")
            return 1
        finally:
            context.close()


if __name__ == "__main__":
    raise SystemExit(main())