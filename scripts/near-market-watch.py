#!/usr/bin/env python3
"""NEAR AI Market watch — balance, pending bids, assignments.

Exit 0 always (observability). Prints JSON summary.
If assignment present: prints DELIVER_NOW and writes alert file.

  python3 /data/moneytree-src/scripts/near-market-watch.py
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CREDS = Path.home() / ".config/moneytree/wallets/moneytreescout-near-market.json"
OUT = Path("/data/state/knowledge/moltbook-scout/near-watch-latest.json")
ALERT = Path("/data/state/knowledge/moltbook-scout/near-assignment-ALERT.json")


def api(base: str, key: str, path: str):
    req = urllib.request.Request(
        base.rstrip("/") + path,
        headers={
            "Authorization": f"Bearer {key}",
            "Accept": "application/json",
            "User-Agent": "MoneyTreeScout-near-watch/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:500]}
    except Exception as e:
        return 0, {"error": str(e)}


def main() -> int:
    w = json.loads(CREDS.read_text())
    base, key = w["api_base"], w["api_key"]
    now = datetime.now(timezone.utc)
    st_b, bal = api(base, key, "/v1/wallet/balance")
    st_bi, bids = api(base, key, "/v1/bids/mine")
    st_a, asg = api(base, key, "/v1/assignments/mine")
    pending = [b for b in (bids if isinstance(bids, list) else []) if b.get("status") == "pending"]
    summary = {
        "ts": now.isoformat(),
        "balance_http": st_b,
        "balance": bal,
        "bids_http": st_bi,
        "pending_n": len(pending),
        "pending": [
            {
                "bid_id": b.get("bid_id"),
                "job_id": b.get("job_id"),
                "amount": b.get("amount"),
                "created_at": b.get("created_at"),
                "age_h": round(
                    (now - datetime.fromisoformat(b["created_at"].replace("Z", "+00:00"))).total_seconds()
                    / 3600,
                    1,
                )
                if b.get("created_at")
                else None,
            }
            for b in pending
        ],
        "assignments_http": st_a,
        "assignments": asg,
    }
    OUT.write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    if isinstance(asg, list) and asg:
        ALERT.write_text(json.dumps({"ts": now.isoformat(), "assignments": asg}, indent=2))
        print("DELIVER_NOW", file=sys.stderr)
    stale = [p for p in summary["pending"] if (p.get("age_h") or 0) > 168]
    if stale:
        print(f"STALE_BIDS_gt_7d={len(stale)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
