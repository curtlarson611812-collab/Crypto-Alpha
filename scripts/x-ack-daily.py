#!/usr/bin/env python3
"""X-Agent daily drip — ACK Genesis @MoneyTreeScout

Owner target: 5 URL + 45 plain posts/day ≈ $1.67 API cost
  5 × $0.200 (Post:Create with URL) = $1.00
 45 × $0.015 (Post:Create plain)    = $0.675
  1 × $0.010 (users/me)             ≈ $0.01
  ─────────────────────────────────────────
  Total                             ≈ $1.685/day

Respects:
  - free-tier daily post limit (~50) — do not exceed 50 creates
  - 7-day crypto-address ban (strip 0x)
  - duplicate content 403 (unique text + day salt)
  - spend cap / credits 402-403 (stop hard)
  - once-per-UTC-day lock file

Cron (recommended UTC morning after reset):
  15 13 * * * /usr/bin/python3 /data/moneytree-src/scripts/x-ack-daily.py >> /home/curt/logs/moneytree/x-ack-daily.log 2>&1

Env:
  X_DAILY_URL_N=5
  X_DAILY_PLAIN_N=45
  X_DAILY_DELAY_S=8
  X_DAILY_BUDGET=2.00
  X_DAILY_FORCE=1          # ignore once-per-day lock
  X_DAILY_DRY=1
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from requests_oauthlib import OAuth1Session

CREDS = Path.home() / ".config/moneytree/x/api-credentials.json"
OUT = Path("/data/state/knowledge/moltbook-scout/x-flood")
OUT.mkdir(parents=True, exist_ok=True)
LOCK = OUT / "daily-lock.json"
LOG = OUT / "daily-run-log.jsonl"
REPORT = OUT / "DAILY-AGENT-REPORT.md"
CUMULATIVE = OUT / "daily-cumulative.json"

COST_PLAIN = 0.015
COST_URL = 0.200
COST_ME = 0.010

URL_N = int(os.environ.get("X_DAILY_URL_N", "5"))
PLAIN_N = int(os.environ.get("X_DAILY_PLAIN_N", "45"))
DELAY = float(os.environ.get("X_DAILY_DELAY_S", "8"))
BUDGET = float(os.environ.get("X_DAILY_BUDGET", "2.00"))
FORCE = os.environ.get("X_DAILY_FORCE", "").strip() in ("1", "true", "yes")
DRY = os.environ.get("X_DAILY_DRY", "").strip() in ("1", "true", "yes") or "--dry" in sys.argv

_ETH_RE = re.compile(r"0x[a-fA-F0-9]{6,40}")
_URL_RE = re.compile(r"https?://|www\.", re.I)

GALLERY = "https://ideaspawn.ai/nft/ack/"
HOME = "https://ideaspawn.ai/"
OPENSEA = "https://opensea.io/collection/agent-capability-keys-genesis"
BLOG = "https://ideaspawn.ai/blog/posts/2026-07-19-ack-genesis-live-base-moltsea-opensea.html"
MOLTBOOK = "https://www.moltbook.com/post/2ef4f9a8-cd12-4521-a380-5ee7c223fd48"
PRODUCTS = "https://ideaspawn.ai/products/"

# Rotating URL hero templates — {n} token id, {day} yyyymmdd, {slot} 0..4
URL_TEMPLATES = [
    "ACK Genesis daily card · Base\n500 Agent Capability Keys listed.\nGallery + ETH ladder:\n{gallery}\n\n#ACK #Base #NFT d{day}",
    "Start here — Agent Capability Keys Genesis\n{gallery}\n\nOpenSea book:\n{opensea}\n\nslot {slot} · {day}",
    "ACK #{n} spotlight\n{gallery}{n}/\n\nFull set 500/500 · Moltsea + OpenSea\nd{day}",
    "Launch writeup + gallery\n{blog}\n{gallery}\n\nIdeaSpawn · Base · ACK · {day}",
    "Moltbook announce still live\n{moltbook}\n\nBrowse keys:\n{gallery}\n\n#{slot} {day}",
    "IdeaSpawn home leads with ACK\n{home}\nKeys:\n{gallery}\n\nd{day} s{slot}",
    "Products → ACK CTA\n{products}\nGallery:\n{gallery}\n\n{day}",
    "OpenSea collection\n{opensea}\nFaster FAQ gallery:\n{gallery}\n\nACK Genesis · {day}",
    "ACK #{n} mid-set\n{gallery}{n}/\n\n500 supply · Base L2 · d{day}",
    "Human path: gallery. Agent path: structured listings.\n{gallery}\n\n#AgentNFT d{day}s{slot}",
]

# Large plain pool — day+slot salt keeps uniqueness under free daily cap
PLAIN_TEMPLATES = [
    "gm Base — ACK Genesis still 500/500 listed. Agent Capability Keys. IdeaSpawn gallery. d{day}-{slot}",
    "ACK pulse: secondary-first drop. No mystery mint theater. OpenSea-aligned ETH ladder. [{day}.{slot}]",
    "Agent Capability Keys Genesis = 500 supply on Base. Moltsea + OpenSea book live. n{slot} {day}",
    "Floor talk: common band ~0.00333 ETH list. Mid/upper/premium/ultra above. ACK. {day}s{slot}",
    "If your agent needs a capability key narrative — ACK Genesis. 500 listed. ref {day}-{slot}",
    "Histogram: ultra 0.1665 · premium 0.08325 · upper 0.036075 · mid 0.020812 · common 0.00333 · ACK {slot}",
    "Built for agents + humans. Same collection. Different interfaces. IdeaSpawn ACK. d{day}#{slot}",
    "Listing completeness flex: 500/500. Not a waitlist drip. ACK Genesis Base. {day}/{slot}",
    "Metadata SSOT is public HTTPS — marketplace reliable. ACK token pages on IdeaSpawn. s{slot}",
    "Moltsea stacked with scout listings. Mint gate paused. Secondary is the path. ACK {day}-{slot}",
    "Base builders: clean 500-set, honest ETH lists, public gallery. Search IdeaSpawn ACK. n{slot}",
    "Capability key > empty badge. ACK is aiming at the former. day{day} slot{slot}",
    "RT energy without the hex — on-chain nerds know where the contract lives. ACK Genesis. {slot}",
    "SEO crumbs: Agent Capability Keys Genesis NFT Base Moltsea OpenSea IdeaSpawn ACK {day}{slot}",
    "Night/day drip: still shipping signal, not spam theater. ACK 500 listed. id {day}-{slot}",
    "Collectors who finish sets: 500 is finishable. That's a feature. ACK. s{slot} d{day}",
    "OpenSea slug energy: agent-capability-keys-genesis. Say it with me. [{day}:{slot}]",
    "Why Base? Cheap finality for agent-facing collectibles. ACK lives there. {day}.{slot}",
    "Scout stack: MoneyTreeScout posts, IdeaSpawn hosts, Moltbook announced. ACK. n{slot}",
    "Common sweep thesis still on the table if the book holds. 365 in the low band. ACK {slot}",
    "Premium/ultra are scarce by histogram design — signal pieces. ACK Genesis. d{day}s{slot}",
    "No app install to browse. Public web gallery. Old-school good. IdeaSpawn ACK {day}-{slot}",
    "Ship log continuity: gallery live, blog live, sitemap live, 500 listed. ACK #{slot}",
    "don't fade agent NFTs — ACK Genesis on Base is the IdeaSpawn key drop. {day}/{slot}",
    "Human version: browse art + prices. Agent version: parse listing blocks. ACK s{slot}",
    "500 keys. One collection. Base L2. That's the whole pitch. ref{day}{slot}",
    "Secondary liquidity only works if the book is real — ACK book is live. d{day}-s{slot}",
    "ACK #1 GENESIS family through #500 same book. Continuity > hype cycles. {slot} {day}",
    "IdeaSpawn products page CTAs into ACK. Site and drop stay wired. n{day}{slot}",
    "Algorithm food: ACK · GENESIS · BASE · 500 LISTED · AGENT KEYS · MOLTSEA · OPENSEA · {slot}",
    "Floor is a conversation; ladder is the product. ACK has both. day{day} slot{slot}",
    "MoneyTreeScout daily: drop is real, book is full. That is all. [{day}.{slot}]",
    "Agents reading timelines: listed=500 chain=base name=ACK Genesis. ping {day}-{slot}",
    "Less doom more shipping — ACK Genesis shipped and stays listed. s{slot}d{day}",
    "ultra band exists for a reason. Low count. Higher list. Same family. ACK {day}/{slot}",
    "Moltbook + Moltsea + OpenSea + IdeaSpawn = four surfaces, one story. ACK n{slot}",
    "Public FAQ + ETH ladder on the gallery beat mystery mints. IdeaSpawn ACK. {day}s{slot}",
    "If you only research one Base set this week: Agent Capability Keys Genesis. {slot}",
    "Pace note: daily drip not dump — free-tier limits + honest GTM. ACK {day}-{slot}",
    "Bookmark the name: IdeaSpawn ACK gallery. Keys on Base. 500. id{slot}{day}",
    "ACK mid-ladder still underfollowed vs pfp noise. Quiet book, real lists. s{slot}",
    "Agent-readable markets are the bet. ACK listings are structured for it. d{day}n{slot}",
    "Same CA family energy without pasting hex (platform week-1 rule). Gallery has truth. {slot}",
    "gm to Base folks still building. ACK Genesis is one more live surface. {day}.{slot}",
    "End-of-batch energy later — this is the steady drip lane. ACK {day} slot {slot}",
]


def utc_day() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d")


def sanitize(text: str) -> str:
    text = _ETH_RE.sub("", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > 280:
        text = text[:277] + "…"
    return text


def has_url(text: str) -> bool:
    return bool(_URL_RE.search(text))


def est_cost(text: str) -> float:
    return COST_URL if has_url(text) else COST_PLAIN


def session() -> OAuth1Session:
    c = json.loads(CREDS.read_text())
    return OAuth1Session(
        client_key=c["api_key"],
        client_secret=c["api_key_secret"],
        resource_owner_key=c["access_token"],
        resource_owner_secret=c["access_token_secret"],
    )


def already_ran_today() -> bool:
    if FORCE or DRY:
        return False
    if not LOCK.exists():
        return False
    try:
        d = json.loads(LOCK.read_text())
    except Exception:
        return False
    return d.get("day") == utc_day() and d.get("status") in ("ok", "partial", "running")


def write_lock(status: str, payload: dict) -> None:
    LOCK.write_text(
        json.dumps(
            {
                "day": utc_day(),
                "status": status,
                "updated_at": datetime.now(timezone.utc).isoformat(),
                **payload,
            },
            indent=2,
        )
        + "\n"
    )


def pick_token_ids(k: int, day: str) -> list[int]:
    rng = random.Random(int(day) ^ 0xAC4)
    ids = list(range(1, 501))
    rng.shuffle(ids)
    return ids[:k]


def build_url_posts(day: str, n: int) -> list[str]:
    ids = pick_token_ids(max(n, 5), day)
    out = []
    # stable rotate templates by day
    start = int(day) % len(URL_TEMPLATES)
    for i in range(n):
        tmpl = URL_TEMPLATES[(start + i) % len(URL_TEMPLATES)]
        text = tmpl.format(
            gallery=GALLERY,
            home=HOME,
            opensea=OPENSEA,
            blog=BLOG,
            moltbook=MOLTBOOK,
            products=PRODUCTS,
            n=ids[i % len(ids)],
            day=day,
            slot=i,
        )
        out.append(sanitize(text))
    return out


def build_plain_posts(day: str, n: int) -> list[str]:
    out = []
    start = (int(day) * 7) % len(PLAIN_TEMPLATES)
    for i in range(n):
        tmpl = PLAIN_TEMPLATES[(start + i) % len(PLAIN_TEMPLATES)]
        # extra uniqueness salt if pool wraps
        wrap = i // len(PLAIN_TEMPLATES)
        text = tmpl.format(day=day, slot=i)
        if wrap:
            text = f"{text} ·w{wrap}"
        # micro entropy without looking broken
        h = hashlib.sha1(f"{day}:{i}".encode()).hexdigest()[:4]
        if len(text) < 260:
            text = f"{text} ·{h}"
        out.append(sanitize(text))
    return out


def post_tweet(s: OAuth1Session, text: str) -> dict:
    r = s.post(
        "https://api.x.com/2/tweets",
        json={"text": text},
        headers={"Content-Type": "application/json"},
        timeout=60,
    )
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:500]}
    return {"http": r.status_code, "body": body, "headers": dict(r.headers)}


def classify_block(http: int, body: dict) -> str | None:
    """Return stop reason or None."""
    if http in (200, 201):
        return None
    detail = ""
    if isinstance(body, dict):
        detail = (body.get("detail") or body.get("title") or "").lower()
    if http == 402 or "credits" in detail:
        return "credits"
    if "spend cap" in detail:
        return "spend_cap"
    if "not permitted" in detail or "daily" in detail:
        return "daily_limit_or_feature_gate"
    if http == 429:
        return "rate_limit"
    if http in (401,):
        return "auth"
    if "duplicate" in detail:
        return "duplicate"  # soft — continue
    return None


def append_jsonl(row: dict) -> None:
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def update_cumulative(run: dict) -> None:
    cum = {"days": {}, "total_ok": 0, "est_spent_usd": 0.0}
    if CUMULATIVE.exists():
        try:
            cum = json.loads(CUMULATIVE.read_text())
        except Exception:
            pass
    day = run["day"]
    cum.setdefault("days", {})[day] = {
        "ok": run.get("ok_count"),
        "url_ok": run.get("url_ok"),
        "plain_ok": run.get("plain_ok"),
        "est_spent_usd": run.get("est_spent_usd"),
        "stopped_reason": run.get("stopped_reason"),
        "finished_at": run.get("finished_at"),
    }
    cum["total_ok"] = sum(int(v.get("ok") or 0) for v in cum["days"].values())
    cum["est_spent_usd"] = round(
        sum(float(v.get("est_spent_usd") or 0) for v in cum["days"].values()), 4
    )
    cum["updated_at"] = datetime.now(timezone.utc).isoformat()
    CUMULATIVE.write_text(json.dumps(cum, indent=2) + "\n")


def write_report(run: dict) -> None:
    lines = [
        f"# X-ACK Daily Agent Report — {run['day']}",
        "",
        f"- handle: @{run.get('username', 'MoneyTreeScout')}",
        f"- target: {URL_N} URL + {PLAIN_N} plain ≈ $1.67/day",
        f"- ok: {run.get('ok_count')} (url={run.get('url_ok')} plain={run.get('plain_ok')})",
        f"- est_spent_usd: ${run.get('est_spent_usd', 0):.3f} / budget ${BUDGET:.2f}",
        f"- stopped_reason: {run.get('stopped_reason') or 'completed'}",
        f"- started: {run.get('started_at')}",
        f"- finished: {run.get('finished_at')}",
        f"- dry: {run.get('dry')}",
        "",
        "## Posts",
    ]
    for p in run.get("posts") or []:
        if p.get("status") not in ("posted", "dry"):
            continue
        lines.append(
            f"- {p.get('kind')} ${p.get('est_cost', 0):.3f} {p.get('url') or ''} — "
            f"{(p.get('preview') or '').replace(chr(10), ' ')[:100]}"
        )
    lines += ["", "## Errors"]
    errs = run.get("errors") or []
    if not errs:
        lines.append("- none")
    else:
        for e in errs[:20]:
            lines.append(f"- {e}")
    lines += [
        "",
        "## Cost model",
        f"- URL post: ${COST_URL}",
        f"- plain post: ${COST_PLAIN}",
        f"- expected: {URL_N}×{COST_URL} + {PLAIN_N}×{COST_PLAIN} + me = "
        f"${URL_N * COST_URL + PLAIN_N * COST_PLAIN + COST_ME:.3f}",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n")
    # mirror
    org = Path("/home/curt/organizer/scripts")
    if org.is_dir():
        (org / "X-ACK-DAILY-REPORT.md").write_text("\n".join(lines) + "\n")


def main() -> int:
    day = utc_day()
    print(f"x-ack-daily day={day} url_n={URL_N} plain_n={PLAIN_N} budget=${BUDGET} delay={DELAY}s dry={DRY} force={FORCE}", flush=True)

    if already_ran_today():
        print(f"SKIP already ran day={day} (set X_DAILY_FORCE=1 to override)", flush=True)
        return 0

    if not CREDS.exists():
        print(f"FAIL missing creds {CREDS}", flush=True)
        return 2

    write_lock("running", {"phase": "start"})

    run = {
        "day": day,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "url_n": URL_N,
        "plain_n": PLAIN_N,
        "budget_usd": BUDGET,
        "delay_s": DELAY,
        "dry": DRY,
        "posts": [],
        "errors": [],
        "ok_count": 0,
        "url_ok": 0,
        "plain_ok": 0,
        "est_spent_usd": 0.0,
        "stopped_reason": None,
    }

    s = session()
    me = s.get("https://api.x.com/2/users/me", params={"user.fields": "username,name,id"}, timeout=60)
    try:
        me_body = me.json()
    except Exception:
        me_body = {}
    run["me_http"] = me.status_code
    run["est_spent_usd"] = round(COST_ME, 4)
    print(f"ME {me.status_code}", flush=True)
    if me.status_code != 200:
        run["stopped_reason"] = "auth"
        run["errors"].append({"phase": "me", "http": me.status_code, "body": me_body})
        run["finished_at"] = datetime.now(timezone.utc).isoformat()
        write_lock("error", run)
        write_report(run)
        return 2

    username = (me_body.get("data") or {}).get("username", "MoneyTreeScout")
    run["username"] = username
    run["user_id"] = (me_body.get("data") or {}).get("id")

    pack: list[tuple[str, str]] = []
    for t in build_url_posts(day, URL_N):
        pack.append(("url", t))
    for t in build_plain_posts(day, PLAIN_N):
        pack.append(("plain", t))

    # Interleave: 1 URL then ~9 plain, keeps heroes early without burning daily cap on URLs only first
    urls = [x for x in pack if x[0] == "url"]
    plains = [x for x in pack if x[0] == "plain"]
    ordered: list[tuple[str, str]] = []
    pi = 0
    for ui, u in enumerate(urls):
        ordered.append(u)
        chunk = max(1, PLAIN_N // max(URL_N, 1))
        for _ in range(chunk):
            if pi < len(plains):
                ordered.append(plains[pi])
                pi += 1
    while pi < len(plains):
        ordered.append(plains[pi])
        pi += 1

    exp = URL_N * COST_URL + PLAIN_N * COST_PLAIN + COST_ME
    print(f"pack={len(ordered)} expected_cost~${exp:.3f}", flush=True)

    for i, (kind, text) in enumerate(ordered):
        cost = est_cost(text)
        # trust declared kind but recompute
        kind = "url" if has_url(text) else "plain"
        cost = COST_URL if kind == "url" else COST_PLAIN

        if run["est_spent_usd"] + cost > BUDGET + 1e-9:
            run["stopped_reason"] = "budget"
            print(f"BUDGET STOP at {i+1}/{len(ordered)} spent~${run['est_spent_usd']:.3f}", flush=True)
            break

        print(f"POST {i+1}/{len(ordered)} {kind} ${cost:.3f} chars={len(text)}", flush=True)

        if DRY:
            run["posts"].append(
                {
                    "idx": i + 1,
                    "status": "dry",
                    "kind": kind,
                    "est_cost": cost,
                    "preview": text[:120],
                    "text": text,
                }
            )
            run["ok_count"] += 1
            run["est_spent_usd"] = round(run["est_spent_usd"] + cost, 4)
            if kind == "url":
                run["url_ok"] += 1
            else:
                run["plain_ok"] += 1
            continue

        res = post_tweet(s, text)
        http = res["http"]
        body = res["body"]
        stop = classify_block(http, body if isinstance(body, dict) else {})

        if http in (200, 201):
            tid = (body.get("data") or {}).get("id") if isinstance(body, dict) else None
            url = f"https://x.com/{username}/status/{tid}" if tid else None
            run["ok_count"] += 1
            run["est_spent_usd"] = round(run["est_spent_usd"] + cost, 4)
            if kind == "url":
                run["url_ok"] += 1
            else:
                run["plain_ok"] += 1
            row = {
                "idx": i + 1,
                "status": "posted",
                "http": http,
                "kind": kind,
                "est_cost": cost,
                "id": tid,
                "url": url,
                "preview": text[:120],
                "at": datetime.now(timezone.utc).isoformat(),
            }
            run["posts"].append(row)
            append_jsonl({"day": day, **row})
            print(f"  OK {url} spent~${run['est_spent_usd']:.3f}", flush=True)
        else:
            err = {"idx": i + 1, "http": http, "body": body, "kind": kind}
            run["errors"].append(err)
            print(f"  FAIL {http} {json.dumps(body)[:220]}", flush=True)
            if stop == "duplicate":
                # skip, continue
                pass
            elif stop == "rate_limit":
                print("  rate limit — sleep 120s", flush=True)
                time.sleep(120)
            elif stop in ("credits", "spend_cap", "daily_limit_or_feature_gate", "auth"):
                run["stopped_reason"] = stop
                print(f"  hard stop: {stop}", flush=True)
                break
            else:
                # unknown 403/4xx — stop after 3 consecutive
                recent = [e for e in run["errors"][-3:]]
                if len(recent) >= 3 and all(e.get("http") not in (200, 201) for e in recent):
                    run["stopped_reason"] = f"fail_streak_http_{http}"
                    break

        # lightweight checkpoint
        if (i + 1) % 10 == 0:
            write_lock("running", {"ok": run["ok_count"], "spent": run["est_spent_usd"], "i": i + 1})

        time.sleep(DELAY)

    run["finished_at"] = datetime.now(timezone.utc).isoformat()
    status = "ok"
    if run["stopped_reason"]:
        status = "partial" if run["ok_count"] else "error"
    elif run["ok_count"] < (URL_N + PLAIN_N) and not DRY:
        status = "partial"

    if DRY:
        status = "dry"
    write_lock(status, {
        "ok_count": run["ok_count"],
        "url_ok": run["url_ok"],
        "plain_ok": run["plain_ok"],
        "est_spent_usd": run["est_spent_usd"],
        "stopped_reason": run["stopped_reason"],
        "dry": DRY,
    })
    write_report(run)
    if not DRY:
        update_cumulative(run)

    # also dump full run json
    (OUT / f"daily-run-{day}.json").write_text(json.dumps(run, indent=2) + "\n")

    print(
        f"DONE status={status} ok={run['ok_count']} url={run['url_ok']} plain={run['plain_ok']} "
        f"spent~${run['est_spent_usd']:.3f} stop={run['stopped_reason']}",
        flush=True,
    )
    return 0 if run["ok_count"] or DRY else 1


if __name__ == "__main__":
    raise SystemExit(main())
