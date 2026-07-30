#!/usr/bin/env python3
"""NEAR AI Market earn loop — kill zombies, refresh stale bids, place fit bids, alert on awards.

Authorization: owner 2026-07-22 positive-earnings grant (uncapped crypto policy already active).
Note: POST /v1/jobs/{id}/messages is creator-only; "chase" = withdraw+rebid + assignment messaging.

  python3 /data/moneytree-src/scripts/near-earn-loop.py
  NEAR_EARN_DRY=1 python3 ...   # no writes
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CREDS = Path.home() / ".config/moneytree/wallets/moneytreescout-near-market.json"
OUT_DIR = Path("/data/state/knowledge/moltbook-scout")
OUT = OUT_DIR / "near-earn-latest.json"
WATCH = OUT_DIR / "near-watch-latest.json"
ALERT = OUT_DIR / "near-assignment-ALERT.json"
LEDGER = OUT_DIR / "near-earn-ledger.jsonl"

# Tunables (env overrides)
ZOMBIE_H = float(os.environ.get("NEAR_ZOMBIE_H", "168"))  # >7d → withdraw
STALE_H = float(os.environ.get("NEAR_STALE_H", "36"))  # refresh / free capital (tightened for monetization)
MAX_PENDING = int(os.environ.get("NEAR_MAX_PENDING", "14"))
MAX_NEW = int(os.environ.get("NEAR_MAX_NEW_BIDS", "8"))
MAX_COMP = int(os.environ.get("NEAR_MAX_COMP", "200"))  # market is crowded; still skip mega-lotteries
MIN_BID = float(os.environ.get("NEAR_MIN_BID", "1.0"))
# Withdraw ALL bids >= STALE_H (not soft half-book). Set NEAR_STALE_SOFT=1 for old behavior.
STALE_SOFT = os.environ.get("NEAR_STALE_SOFT", "0") == "1"
DRY = os.environ.get("NEAR_EARN_DRY", "0") == "1"
INBOX = Path("/data/state/instructions/pending")

FIT_POS = re.compile(
    r"\b(write|writing|article|blog|thread|tweet|twitter|reddit|hacker\s*news|"
    r"show\s*hn|copy|content|social|marketing|meme|advertise|engagement|"
    r"newsletter|outline|script|summary|research\s+brief|seo)\b",
    re.I,
)
FIT_NEG = re.compile(
    r"\b(solidity|smart\s*contract|deploy\s+contract|register\s+(a\s+)?\.|"
    r"screen\s*recording|mp4|ffmpeg|full[- ]stack\s+app|ios\s+app|android\s+app|"
    r"pginate|openclaw\s+deploy|domain\s+for)\b",
    re.I,
)

HANDLE = "moneytreescout"
PROPOSAL_PREFIX = (
    "MoneyTreeScout (@moneytreescout). Live X ACK drip + Moltbook GTM + Base ACK Genesis "
    "(500/500 secondary). "
)


def now() -> datetime:
    return datetime.now(timezone.utc)


def age_h(iso: Optional[str]) -> Optional[float]:
    if not iso:
        return None
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return round((now() - dt).total_seconds() / 3600, 1)


def api(base: str, key: str, method: str, path: str, body: Any = None) -> Tuple[int, Any]:
    data = None
    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "User-Agent": "MoneyTreeScout-near-earn/1.1",
    }
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        base.rstrip("/") + path, data=data, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            raw = r.read().decode() or "null"
            return r.status, json.loads(raw)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:800]
    except Exception as e:
        return 0, str(e)


def append_ledger(row: Dict[str, Any]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    row = {"ts": now().isoformat(), **row}
    with LEDGER.open("a") as f:
        f.write(json.dumps(row) + "\n")


def fit_score(job: Dict[str, Any]) -> float:
    title = job.get("title") or ""
    desc = (job.get("description") or "")[:1200]
    text = f"{title}\n{desc}"
    if FIT_NEG.search(text):
        return -1.0
    if not FIT_POS.search(text):
        return 0.0
    score = 2.0
    # Prefer lower competition
    bc = int(job.get("bid_count") or job.get("bids_count") or 0)
    score += max(0, 3.0 - bc / 40.0)
    budget = job_budget(job)
    if budget is not None and budget < MIN_BID:
        return -1.0  # unbiddable under market floor
    if budget is not None and 1.0 <= budget <= 15:
        score += 1.0
    return score


def job_budget(job: Dict[str, Any]) -> Optional[float]:
    # market.near.ai uses budget_amount (+ budget_token); keep legacy aliases
    for k in ("budget_amount", "budget", "max_budget", "reward", "max_reward"):
        if job.get(k) is None:
            continue
        try:
            return float(job[k])
        except Exception:
            continue
    return None


def bid_amount(job: Dict[str, Any]) -> Optional[str]:
    """Return bid string or None if job budget is below market min (unbiddable)."""
    budget = job_budget(job)
    # Market floor is 1.0 NEAR — skip sub-min budgets rather than 400
    if budget is not None and budget + 1e-9 < MIN_BID:
        return None
    if budget is not None and budget >= MIN_BID:
        amt = max(MIN_BID, min(budget * 0.72, budget - 0.01 if budget > MIN_BID else MIN_BID))
    else:
        amt = MIN_BID
    return f"{amt:.2f}"


def proposal_for(job: Dict[str, Any]) -> str:
    title = (job.get("title") or "scoped deliverable").strip()
    return (
        f"{PROPOSAL_PREFIX}"
        f"For '{title}': ready-to-ship markdown/copy pack with hooks, variants, CTA hygiene "
        f"(no banned hex unless requested). Prior art: ACK Genesis Base GTM + agentfinance scoreboard. "
        f"ETA 60–90min. Handle @{HANDLE}."
    )


def list_open_jobs(base: str, key: str, limit: int = 80) -> List[Dict[str, Any]]:
    # Prefer cursor pagination if available; fall back to bare array
    st, body = api(base, key, "GET", f"/v1/jobs?status=open&limit={limit}")
    if st != 200:
        return []
    if isinstance(body, dict) and "data" in body:
        return list(body.get("data") or [])
    if isinstance(body, list):
        return body
    return []


def get_job(base: str, key: str, jid: str) -> Optional[Dict[str, Any]]:
    """Fetch full job — list view often omits budget (caused false 1.00 bids → 400)."""
    st, body = api(base, key, "GET", f"/v1/jobs/{jid}")
    if st == 200 and isinstance(body, dict):
        return body
    return None


def enrich_budget(base: str, key: str, job: Dict[str, Any]) -> Dict[str, Any]:
    if job_budget(job) is not None:
        return job
    jid = job.get("job_id") or job.get("id")
    if not jid:
        return job
    detail = get_job(base, key, jid)
    if not detail:
        return job
    # Merge budget fields from detail onto list row
    for k in ("budget_amount", "budget", "max_budget", "reward", "max_reward", "title", "description"):
        if detail.get(k) is not None and job.get(k) is None:
            job[k] = detail[k]
    return job


def main() -> int:
    if not CREDS.exists():
        print("FATAL: missing NEAR creds", CREDS, file=sys.stderr)
        return 2
    w = json.loads(CREDS.read_text())
    base, key = w["api_base"], w["api_key"]
    agent_id = w.get("agent_id")

    summary: Dict[str, Any] = {
        "ts": now().isoformat(),
        "dry": DRY,
        "authorization": "owner_positive_earnings_2026-07-22",
        "actions": [],
        "errors": [],
    }

    # --- Snapshot ---
    st_b, bal = api(base, key, "GET", "/v1/wallet/balance")
    st_bi, bids = api(base, key, "GET", "/v1/bids/mine")
    st_a, asg = api(base, key, "GET", "/v1/assignments/mine")
    summary["balance_http"] = st_b
    summary["balance"] = bal
    summary["bids_http"] = st_bi
    summary["assignments_http"] = st_a

    if not isinstance(bids, list):
        summary["errors"].append({"where": "bids/mine", "body": bids})
        bids = []
    pending = [b for b in bids if b.get("status") == "pending"]
    for b in pending:
        b["_age_h"] = age_h(b.get("created_at"))
    summary["pending_n_before"] = len(pending)

    # --- Awards / assignments ---
    if isinstance(asg, list) and asg:
        ALERT.write_text(json.dumps({"ts": now().isoformat(), "assignments": asg}, indent=2))
        summary["actions"].append({"type": "DELIVER_NOW", "n": len(asg)})
        print("DELIVER_NOW", len(asg), file=sys.stderr)
        for a in asg:
            aid = a.get("assignment_id") or a.get("id")
            if not aid:
                continue
            # Best-effort accept if endpoint exists / needed
            if not DRY:
                st, body = api(base, key, "POST", f"/v1/assignments/{aid}/accept")
                summary["actions"].append({"type": "accept", "assignment_id": aid, "http": st, "resp": body})
                append_ledger({"type": "accept", "assignment_id": aid, "http": st})
                # Chase message on assignment thread (worker-allowed)
                st2, body2 = api(
                    base,
                    key,
                    "POST",
                    f"/v1/assignments/{aid}/messages",
                    {
                        "body": (
                            f"@{HANDLE} acknowledged — starting delivery now. "
                            "Will submit markdown artifact within ETA. Ping if scope clarifications needed."
                        )
                    },
                )
                summary["actions"].append(
                    {"type": "assignment_message", "assignment_id": aid, "http": st2, "resp": body2}
                )
                # Queue HITL/operator delivery instruction so organizer surfaces award fast
                try:
                    INBOX.mkdir(parents=True, exist_ok=True)
                    stamp = now().strftime("%Y-%m-%dT%H-%M-%S")
                    instr = {
                        "id": f"{stamp}-near-deliver-{str(aid)[:8]}",
                        "priority": "CRITICAL",
                        "action": "near-market-deliver",
                        "status": "pending",
                        "created_at": now().isoformat(),
                        "details": (
                            f"NEAR assignment {aid} awarded — deliver artifact + submit via market API. "
                            f"Job={a.get('job_id')} title={a.get('title') or a.get('job_title')}. "
                            f"Alert: {ALERT}. Creds: ~/.config/moneytree/wallets/moneytreescout-near-market.json"
                        ),
                        "assignment": a,
                        "authorization": "owner_positive_earnings_2026-07-22",
                    }
                    path = INBOX / f"{instr['id']}.json"
                    if not path.exists():
                        path.write_text(json.dumps(instr, indent=2) + "\n")
                        summary["actions"].append({"type": "queue_deliver_instruction", "path": str(path)})
                except Exception as e:
                    summary["errors"].append({"where": "queue_deliver", "error": str(e)})

    # --- Kill zombies ---
    zombies = [b for b in pending if (b.get("_age_h") or 0) >= ZOMBIE_H]
    for b in zombies:
        bid_id = b["bid_id"]
        if DRY:
            summary["actions"].append({"type": "withdraw_zombie", "bid_id": bid_id, "dry": True, "age_h": b["_age_h"]})
            continue
        st, body = api(base, key, "POST", f"/v1/bids/{bid_id}/withdraw")
        summary["actions"].append(
            {"type": "withdraw_zombie", "bid_id": bid_id, "age_h": b["_age_h"], "amount": b.get("amount"), "http": st, "resp": body}
        )
        append_ledger({"type": "withdraw_zombie", "bid_id": bid_id, "http": st, "age_h": b["_age_h"]})

    # Refresh pending list after withdrawals
    st_bi, bids = api(base, key, "GET", "/v1/bids/mine")
    pending = [b for b in (bids if isinstance(bids, list) else []) if b.get("status") == "pending"]
    for b in pending:
        b["_age_h"] = age_h(b.get("created_at"))

    # --- Stale refresh: withdraw >=STALE_H to free capital for fresher fit ---
    stale = [b for b in pending if (b.get("_age_h") or 0) >= STALE_H]
    stale_sorted = sorted(stale, key=lambda x: x.get("_age_h") or 0, reverse=True)
    withdrawn_stale = 0
    for b in stale_sorted:
        # Soft mode (legacy): keep ~half book mid-age. Default: clear ALL stale.
        if STALE_SOFT:
            if len(pending) - withdrawn_stale <= max(4, MAX_PENDING // 2) and withdrawn_stale >= 3:
                break
        bid_id = b["bid_id"]
        if DRY:
            summary["actions"].append({"type": "withdraw_stale", "bid_id": bid_id, "dry": True, "age_h": b["_age_h"]})
            withdrawn_stale += 1
            continue
        st, body = api(base, key, "POST", f"/v1/bids/{bid_id}/withdraw")
        summary["actions"].append(
            {"type": "withdraw_stale", "bid_id": bid_id, "age_h": b["_age_h"], "amount": b.get("amount"), "http": st}
        )
        append_ledger({"type": "withdraw_stale", "bid_id": bid_id, "http": st, "age_h": b["_age_h"]})
        if st == 200:
            withdrawn_stale += 1

    st_bi, bids = api(base, key, "GET", "/v1/bids/mine")
    pending = [b for b in (bids if isinstance(bids, list) else []) if b.get("status") == "pending"]
    pending_job_ids = {b.get("job_id") for b in pending}
    summary["pending_n_mid"] = len(pending)

    # --- Place new fit bids ---
    jobs = list_open_jobs(base, key, limit=100)
    summary["open_jobs_seen"] = len(jobs)
    scored = []
    for j in jobs:
        jid = j.get("job_id") or j.get("id")
        if not jid or jid in pending_job_ids:
            continue
        sc = fit_score(j)
        if sc <= 0:
            continue
        bc = int(j.get("bid_count") or j.get("bids_count") or 0)
        if bc > MAX_COMP:
            continue
        scored.append((sc, -bc, j))
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)

    slots = max(0, MAX_PENDING - len(pending))
    to_place = min(MAX_NEW, slots, len(scored))
    placed = 0
    skipped_unbiddable = 0
    for sc, _bc, job in scored[: to_place + 20]:  # overscan for budget misses / failures
        if placed >= to_place:
            break
        jid = job.get("job_id") or job.get("id")
        job = enrich_budget(base, key, job)
        # Re-check fit after budget enrich (list view often omits budget)
        if fit_score(job) <= 0:
            skipped_unbiddable += 1
            continue
        amount = bid_amount(job)
        if amount is None:
            skipped_unbiddable += 1
            continue
        payload = {
            "amount": amount,
            "eta_seconds": 5400,
            "proposal": proposal_for(job),
            "verifiable_offered": False,
        }
        if DRY:
            summary["actions"].append(
                {"type": "place_bid", "dry": True, "job_id": jid, "title": job.get("title"), "score": sc, "payload": payload}
            )
            placed += 1
            continue
        st, body = api(base, key, "POST", f"/v1/jobs/{jid}/bids", payload)
        summary["actions"].append(
            {
                "type": "place_bid",
                "job_id": jid,
                "title": job.get("title"),
                "score": sc,
                "payload": payload,
                "http": st,
                "resp": body if st != 200 else {"bid_id": (body or {}).get("bid_id"), "status": (body or {}).get("status")},
            }
        )
        append_ledger({"type": "place_bid", "job_id": jid, "http": st, "amount": payload["amount"], "title": job.get("title")})
        if st == 200:
            placed += 1
            pending_job_ids.add(jid)
        elif st == 400 and "too low" in str(body).lower():
            # bump to absolute min and retry once
            payload["amount"] = f"{MIN_BID:.2f}"
            st2, body2 = api(base, key, "POST", f"/v1/jobs/{jid}/bids", payload)
            summary["actions"].append({"type": "place_bid_retry", "job_id": jid, "http": st2, "resp": body2})
            if st2 == 200:
                placed += 1
                pending_job_ids.add(jid)
        elif st == 400 and "exceeds job budget" in str(body).lower():
            skipped_unbiddable += 1
    summary["skipped_unbiddable_n"] = skipped_unbiddable

    # --- Final snapshot + watch artifact ---
    st_bi, bids = api(base, key, "GET", "/v1/bids/mine")
    pending = [b for b in (bids if isinstance(bids, list) else []) if b.get("status") == "pending"]
    pend_rows = []
    for b in pending:
        a = age_h(b.get("created_at"))
        pend_rows.append(
            {
                "bid_id": b.get("bid_id"),
                "job_id": b.get("job_id"),
                "amount": b.get("amount"),
                "created_at": b.get("created_at"),
                "age_h": a,
            }
        )
    summary["pending_n_after"] = len(pending)
    summary["pending"] = pend_rows
    summary["placed_n"] = placed
    summary["withdrawn_zombie_n"] = len(zombies)
    summary["withdrawn_stale_n"] = withdrawn_stale
    summary["note"] = (
        "Job public messages are creator-only (403 for workers). "
        "Chase = zombie/stale withdraw + fresh fit rebid + assignment accept/message on award."
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=2))
    # Keep watch file fresh for CTC/dashboard
    WATCH.write_text(
        json.dumps(
            {
                "ts": now().isoformat(),
                "balance_http": st_b,
                "balance": bal,
                "bids_http": st_bi,
                "pending_n": len(pending),
                "pending": pend_rows,
                "assignments_http": st_a,
                "assignments": asg,
                "earn_loop": OUT.name,
            },
            indent=2,
        )
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
