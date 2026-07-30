#!/usr/bin/env python3
"""Automated PayPal fulfillment for ideaspawn.ai products.

Detects payments via:
  1. PayPal IPN POST /api/paypal-ipn
  2. Inbox poll — PayPal notification emails to moneytreescout@ideaspawn.ai

Delivers via signed download link emailed to payer (Resend API or SMTP).
"""
from __future__ import annotations

import argparse
import email.utils
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

PRODUCTS_ROOT = Path(os.environ.get("PRODUCTS_ROOT", "/data/public/products"))
CATALOG_PATH = Path(os.environ.get("CATALOG_PATH", str(PRODUCTS_ROOT / "catalog.json")))
STATE_ROOT = Path(os.environ.get("FULFILLMENT_STATE", "/data/state/fulfillment"))
INBOX_ROOT = Path(os.environ.get("INBOX_ROOT", "/data/state/inbox"))
MAILBOX = os.environ.get("FULFILLMENT_MAILBOX", "moneytreescout")

FULFILLMENT_SECRET = os.environ.get("FULFILLMENT_SECRET", "")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASS = os.environ.get("SMTP_PASS", "")
FROM_EMAIL = os.environ.get("FULFILLMENT_FROM", "orders@ideaspawn.ai")
REPLY_TO = os.environ.get("FULFILLMENT_REPLY_TO", "moneytreescout@ideaspawn.ai")
PUBLIC_BASE = os.environ.get("FULFILLMENT_PUBLIC_BASE", "https://ideaspawn.ai").rstrip("/")
TOKEN_TTL_HOURS = int(os.environ.get("FULFILLMENT_TOKEN_TTL_HOURS", "72"))
PAYPAL_VERIFY_URL = os.environ.get(
    "PAYPAL_IPN_VERIFY_URL", "https://ipnpb.paypal.com/cgi-bin/webscr"
)
PORT = int(os.environ.get("FULFILLMENT_PORT", "8788"))
HOST = os.environ.get("FULFILLMENT_HOST", "0.0.0.0")
POLL_INTERVAL = int(os.environ.get("FULFILLMENT_POLL_SECONDS", "90"))


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_state() -> None:
    for sub in ("processed", "tokens", "queue", "logs"):
        (STATE_ROOT / sub).mkdir(parents=True, exist_ok=True)
    if not FULFILLMENT_SECRET:
        secret_file = STATE_ROOT / "secret.txt"
        if secret_file.exists():
            os.environ["FULFILLMENT_SECRET"] = secret_file.read_text().strip()
        else:
            generated = secrets.token_hex(32)
            secret_file.write_text(generated)
            secret_file.chmod(0o600)
            os.environ["FULFILLMENT_SECRET"] = generated


def log_event(event: str, data: dict) -> None:
    row = {"ts": utcnow().isoformat(), "event": event, **data}
    path = STATE_ROOT / "logs" / "fulfillment.jsonl"
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    print(f"[fulfillment] {event}: {json.dumps(data, default=str)[:300]}")


def load_catalog() -> dict:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def already_processed(key: str) -> bool:
    marker = STATE_ROOT / "processed" / f"{key}.json"
    return marker.exists()


def mark_processed(key: str, record: dict) -> None:
    marker = STATE_ROOT / "processed" / f"{key}.json"
    marker.write_text(json.dumps(record, indent=2), encoding="utf-8")


def parse_amount(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "")
    m = re.search(r"(\d+(?:\.\d{1,2})?)", s)
    return float(m.group(1)) if m else None


def resolve_sku(amount: float, hint: str = "") -> dict | None:
    catalog = load_catalog()
    hint_l = hint.lower()
    matches = [s for s in catalog.get("skus", []) if float(s.get("amount_usd", -1)) == amount]
    if not matches:
        return catalog.get("amount_fallback", {}).get(str(int(amount)))

    for sku in matches:
        hints = sku.get("match_hints", [])
        if hints and any(h in hint_l for h in hints):
            return sku

    if len(matches) > 1 and not hint_l.strip():
        fallback = catalog.get("amount_fallback", {}).get(str(int(amount)))
        if fallback:
            return fallback

    for sku in matches:
        if not sku.get("match_hints"):
            return sku
    return matches[0]


def make_token(txn_key: str, sku: str, payer_email: str, files: list[str]) -> str:
    secret = os.environ.get("FULFILLMENT_SECRET", FULFILLMENT_SECRET)
    token_id = secrets.token_urlsafe(24)
    expires = (utcnow() + timedelta(hours=TOKEN_TTL_HOURS)).isoformat()
    payload = {
        "id": token_id,
        "txn": txn_key,
        "sku": sku,
        "email": payer_email,
        "files": files,
        "expires": expires,
    }
    (STATE_ROOT / "tokens" / f"{token_id}.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    sig = hmac.new(secret.encode(), token_id.encode(), hashlib.sha256).hexdigest()[:16]
    return f"{token_id}.{sig}"


def verify_token(token: str) -> dict | None:
    secret = os.environ.get("FULFILLMENT_SECRET", FULFILLMENT_SECRET)
    if "." not in token:
        return None
    token_id, sig = token.rsplit(".", 1)
    expected = hmac.new(secret.encode(), token_id.encode(), hashlib.sha256).hexdigest()[:16]
    if not hmac.compare_digest(sig, expected):
        return None
    path = STATE_ROOT / "tokens" / f"{token_id}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if utcnow() > datetime.fromisoformat(data["expires"]):
        return None
    return data


def build_download_url(token: str) -> str:
    return f"{PUBLIC_BASE}/dl/{token}"


def send_email(to_addr: str, subject: str, body: str, attachment: Path | None = None) -> bool:
    if RESEND_API_KEY:
        payload: dict[str, Any] = {
            "from": FROM_EMAIL,
            "to": [to_addr],
            "subject": subject,
            "text": body,
            "reply_to": REPLY_TO,
        }
        if attachment and attachment.exists() and attachment.stat().st_size < 5_000_000:
            import base64

            payload["attachments"] = [
                {
                    "filename": attachment.name,
                    "content": base64.b64encode(attachment.read_bytes()).decode(),
                }
            ]
        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {RESEND_API_KEY}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read())
            log_event("email_sent_resend", {"to": to_addr, "id": result.get("id")})
            return True
        except Exception as exc:
            log_event("email_failed_resend", {"to": to_addr, "error": str(exc)})
            return False

    if SMTP_HOST and SMTP_USER and SMTP_PASS:
        msg = MIMEMultipart()
        msg["From"] = FROM_EMAIL
        msg["To"] = to_addr
        msg["Reply-To"] = REPLY_TO
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))
        if attachment and attachment.exists():
            part = MIMEApplication(attachment.read_bytes(), Name=attachment.name)
            part["Content-Disposition"] = f'attachment; filename="{attachment.name}"'
            msg.attach(part)
        try:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
                smtp.starttls()
                smtp.login(SMTP_USER, SMTP_PASS)
                smtp.send_message(msg)
            log_event("email_sent_smtp", {"to": to_addr})
            return True
        except Exception as exc:
            log_event("email_failed_smtp", {"to": to_addr, "error": str(exc)})
            return False

    log_event("email_skipped_no_transport", {"to": to_addr})
    return False


def fulfill_payment(
    *,
    txn_id: str,
    payer_email: str,
    amount: float,
    source: str,
    hint: str = "",
) -> dict:
    if not payer_email or "@" not in payer_email:
        return {"ok": False, "error": "missing payer email"}

    if already_processed(txn_id):
        return {"ok": True, "duplicate": True, "txn_id": txn_id}

    sku_entry = resolve_sku(amount, hint)
    if not sku_entry:
        log_event("sku_unmatched", {"txn_id": txn_id, "amount": amount, "hint": hint})
        return {"ok": False, "error": f"no SKU for amount {amount}"}

    if sku_entry.get("manual_fulfillment"):
        mark_processed(
            txn_id,
            {
                "txn_id": txn_id,
                "amount": amount,
                "sku": sku_entry["sku"],
                "payer_email": payer_email,
                "source": source,
                "status": "manual_queue",
                "ts": utcnow().isoformat(),
            },
        )
        log_event("manual_fulfillment_queued", {"txn_id": txn_id, "sku": sku_entry["sku"]})
        return {"ok": True, "manual": True, "sku": sku_entry["sku"]}

    files = sku_entry.get("deliverables", [])
    token = make_token(txn_id, sku_entry["sku"], payer_email, files)
    url = build_download_url(token)

    primary = PRODUCTS_ROOT / files[0] if files else None
    attach = primary if primary and primary.suffix in {".tar.gz", ".zip", ".tgz"} else None

    body = (
        f"Thanks for your purchase of {sku_entry['title']}.\n\n"
        f"Download (expires in {TOKEN_TTL_HOURS}h):\n{url}\n\n"
        f"Transaction: {txn_id}\n"
        f"30-day refund: reply to this email with your PayPal receipt.\n\n"
        f"— IdeaSpawn / moneytreescout\n"
    )
    emailed = send_email(
        payer_email,
        f"Your download: {sku_entry['title']}",
        body,
        attachment=attach,
    )

    record = {
        "txn_id": txn_id,
        "amount": amount,
        "sku": sku_entry["sku"],
        "title": sku_entry["title"],
        "payer_email": payer_email,
        "source": source,
        "download_url": url,
        "emailed": emailed,
        "status": "fulfilled" if emailed else "fulfilled_pending_email",
        "ts": utcnow().isoformat(),
    }
    mark_processed(txn_id, record)
    log_event("payment_fulfilled", record)
    return {"ok": True, **record}


def verify_paypal_ipn(params: dict[str, str]) -> bool:
    payload = urllib.parse.urlencode({"cmd": "_notify-validate", **params}).encode()
    req = urllib.request.Request(PAYPAL_VERIFY_URL, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode().strip()
        return body == "VERIFIED"
    except Exception as exc:
        log_event("ipn_verify_failed", {"error": str(exc)})
        return False


def handle_ipn(params: dict[str, str]) -> dict:
    status = params.get("payment_status", "").lower()
    if status not in {"completed", "processed"}:
        return {"ok": False, "ignored": True, "reason": f"status={status}"}

    txn_id = params.get("txn_id") or params.get("tx") or ""
    if not txn_id:
        return {"ok": False, "error": "missing txn_id"}

    amount = parse_amount(params.get("mc_gross") or params.get("amount"))
    if amount is None:
        return {"ok": False, "error": "missing amount"}

    payer_email = params.get("payer_email", "")
    hint = " ".join(
        filter(
            None,
            [
                params.get("item_name", ""),
                params.get("item_number", ""),
                params.get("memo", ""),
                params.get("product_name", ""),
            ],
        )
    )
    return fulfill_payment(
        txn_id=txn_id,
        payer_email=payer_email,
        amount=amount,
        source="paypal_ipn",
        hint=hint,
    )


PAYPAL_FROM_RE = re.compile(r"paypal\.com|paypal\.co", re.I)
AMOUNT_RE = re.compile(
    r"(?:\$|USD\s*)(\d+(?:\.\d{2})?)|(\d+(?:\.\d{2})?)\s*(?:USD|U\.S\.\s*Dollars)",
    re.I,
)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
TXN_RE = re.compile(r"(?:Transaction ID|Txn ID|transaction id)[:\s#]*([A-Z0-9]{10,})", re.I)


def parse_paypal_inbox_message(data: dict) -> dict | None:
    blob = json.dumps(data)
    from_field = data.get("from", "")
    subject = data.get("subject", "")
    if not PAYPAL_FROM_RE.search(from_field) and "paypal" not in subject.lower():
        if "payment" not in subject.lower() and "money" not in subject.lower():
            return None

    amount = None
    for m in AMOUNT_RE.finditer(blob):
        amount = float(m.group(1) or m.group(2))
        break
    if amount is None:
        return None

    payer_email = ""
    # PayPal seller notifications often include buyer email
    for pat in [
        r"(?:sent (?:you )?by|from|buyer)[:\s]+<?([\w.+-]+@[\w.-]+\.\w+)>?",
        r"([\w.+-]+@[\w.-]+\.\w+)\s+(?:has sent|sent you)",
    ]:
        m = re.search(pat, blob, re.I)
        if m:
            payer_email = m.group(1)
            break

    txn_id = ""
    m = TXN_RE.search(blob)
    if m:
        txn_id = m.group(1)
    if not txn_id:
        txn_id = f"inbox-{hashlib.sha256(blob.encode()).hexdigest()[:16]}"

    hint = subject + " " + blob[:2000]
    return {
        "txn_id": txn_id,
        "payer_email": payer_email,
        "amount": amount,
        "hint": hint,
        "source": "inbox_paypal_email",
    }


def process_inbox_once() -> int:
    inbox_dir = INBOX_ROOT / MAILBOX
    if not inbox_dir.exists():
        return 0
    processed = 0
    for path in sorted(inbox_dir.glob("*.json")):
        marker = STATE_ROOT / "processed" / f"inbox-file-{path.name}.json"
        if marker.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue

        parsed = parse_paypal_inbox_message(data)
        marker.write_text(json.dumps({"scanned_at": utcnow().isoformat()}), encoding="utf-8")
        if not parsed:
            continue
        if not parsed.get("payer_email"):
            log_event("inbox_paypal_no_payer_email", {"file": path.name, "amount": parsed["amount"]})
            continue
        result = fulfill_payment(**parsed)
        if result.get("ok"):
            processed += 1
    return processed


class Handler(BaseHTTPRequestHandler):
    def _json(self, code: int, obj: dict) -> None:
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._json(
                200,
                {
                    "status": "ok",
                    "resend": bool(RESEND_API_KEY),
                    "smtp": bool(SMTP_HOST and SMTP_USER),
                    "catalog": str(CATALOG_PATH),
                },
            )
            return

        if self.path.startswith("/dl/"):
            token = self.path.split("/dl/", 1)[1].split("?", 1)[0]
            meta = verify_token(token)
            if not meta:
                self.send_response(403)
                self.end_headers()
                self.wfile.write(b"Invalid or expired download link.")
                return
            files = meta.get("files") or []
            if not files:
                self.send_response(404)
                self.end_headers()
                return
            target = PRODUCTS_ROOT / files[0]
            if not target.exists() or not target.is_file():
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"File not found.")
                return
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{target.name}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        self._json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/paypal-ipn":
            self._json(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8", errors="replace")
        params = dict(urllib.parse.parse_qsl(body, keep_blank_values=True))
        if not verify_paypal_ipn(params):
            self._json(400, {"error": "ipn verification failed"})
            return
        result = handle_ipn(params)
        self._json(200, result)

    def log_message(self, fmt, *args):
        print(f"[fulfillment] {self.address_string()} {fmt % args}")


def poll_loop(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            n = process_inbox_once()
            if n:
                log_event("inbox_poll_fulfilled", {"count": n})
        except Exception as exc:
            log_event("inbox_poll_error", {"error": str(exc)})
        stop.wait(POLL_INTERVAL)


def main() -> None:
    ensure_state()
    parser = argparse.ArgumentParser(description="ideaspawn PayPal fulfillment")
    parser.add_argument("command", choices=["serve", "poll-once", "test-sku"])
    parser.add_argument("--no-poll", action="store_true", help="serve without inbox polling")
    parser.add_argument("--amount", type=float, default=49)
    args = parser.parse_args()

    if args.command == "test-sku":
        sku = resolve_sku(args.amount)
        print(json.dumps(sku, indent=2))
        return

    if args.command == "poll-once":
        n = process_inbox_once()
        print(f"fulfilled {n}")
        return

    stop = threading.Event()
    if not args.no_poll:
        threading.Thread(target=poll_loop, args=(stop,), daemon=True).start()

    server = HTTPServer((HOST, PORT), Handler)
    print(f"Fulfillment on {HOST}:{PORT} | catalog={CATALOG_PATH}")
    print(f"  resend={'yes' if RESEND_API_KEY else 'NO'} smtp={'yes' if SMTP_HOST else 'NO'}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        stop.set()


if __name__ == "__main__":
    main()