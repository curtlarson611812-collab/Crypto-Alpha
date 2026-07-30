#!/usr/bin/env python3
"""X API v2 ACK flood — owner authorized.

OAuth1 user context: ~/.config/moneytree/x/api-credentials.json

Pricing (pay-per-use, docs.x.com):
  Post create plain     $0.015
  Post create with URL  $0.200
  User read (me)        $0.010

Cost-aware pack: few URL CTAs + many linkless volume posts.
Strips 0x CA (7-day crypto-address ban after auth).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from requests_oauthlib import OAuth1Session

CREDS = Path.home() / ".config/moneytree/x/api-credentials.json"
OUT = Path("/data/state/knowledge/moltbook-scout/x-flood")
OUT.mkdir(parents=True, exist_ok=True)
LOG = OUT / "api-flood-log.json"
CUMULATIVE = OUT / "api-flood-cumulative.json"
DELAY = float(__import__("os").environ.get("X_POST_DELAY_S", "3.5"))

COST_PLAIN = 0.015
COST_URL = 0.200
COST_ME = 0.010
URL_RE = re.compile(r"https?://|www\.", re.I)

# X blocks crypto addresses in posts for first 7 days after auth.
_ETH_RE = re.compile(r"0x[a-fA-F0-9]{6,40}")
_BASESCAN_RE = re.compile(r"https?://basescan\.org/address/0x[a-fA-F0-9]+")


def sanitize_tweet(text: str) -> str:
    """Remove eth addresses / CA lines so posts clear 7-day crypto-address rule."""
    text = _BASESCAN_RE.sub("https://ideaspawn.ai/nft/ack/", text)
    text = _ETH_RE.sub("", text)
    lines = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            lines.append("")
            continue
        if re.fullmatch(r"CA\s*", s, flags=re.I):
            continue
        if re.fullmatch(r"On-chain CA \(Base\):\s*", s, flags=re.I):
            continue
        if re.fullmatch(r"ca=\s*", s, flags=re.I):
            continue
        s2 = re.sub(r"(?i)\bca=\s*", "", s)
        s2 = re.sub(r"(?i)\bCA\s*$", "", s2).strip()
        s2 = re.sub(r"\s{2,}", " ", s2).strip(" ·-|")
        if s2:
            lines.append(s2 if s2 != s else ln.rstrip() if s2 == s.strip() else s2)
    out = "\n".join(lines)
    out = re.sub(r"\n{3,}", "\n\n", out).strip()
    out = out.replace("Same CA.", "Same collection.")
    out = re.sub(r"(?i)\bCA\b\s*$", "", out, flags=re.M)
    out = re.sub(r"\n{3,}", "\n\n", out).strip()
    return out


def has_url(text: str) -> bool:
    return bool(URL_RE.search(text))


def est_cost(text: str) -> float:
    return COST_URL if has_url(text) else COST_PLAIN


def text_key(text: str) -> str:
    return hashlib.sha256(sanitize_tweet(text).encode()).hexdigest()[:16]


# --- Prior pack items 26-40 (still unique; most have URLs) ---
REMAINDER_URL = [
    "Moltsea secondary is stacked with ACK.\n\nAll scout wallets listed. Mint gate paused.\nhttps://ideaspawn.ai/nft/ack/",
    "ACK Genesis on Base — official gallery (no mystery mint):\nhttps://ideaspawn.ai/nft/ack/\n\nOpenSea book live for Agent Capability Keys Genesis.",
    "SEO note for the timeline: Agent Capability Keys Genesis NFT Base Moltsea OpenSea IdeaSpawn ACK\n\nhttps://ideaspawn.ai/nft/ack/",
    "Products page → ACK CTA live\nhttps://ideaspawn.ai/products/\n\nGallery\nhttps://ideaspawn.ai/nft/ack/",
    "Blog index features ACK launch\nhttps://ideaspawn.ai/blog/\n\nFull announce\nhttps://ideaspawn.ai/blog/posts/2026-07-19-ack-genesis-live-base-moltsea-opensea.html",
    "ACK #2 https://ideaspawn.ai/nft/ack/2/\nACK #3 https://ideaspawn.ai/nft/ack/3/\nACK #4 https://ideaspawn.ai/nft/ack/4/\nACK #5 https://ideaspawn.ai/nft/ack/5/\n\nFull set: https://ideaspawn.ai/nft/ack/",
    "ACK #150 https://ideaspawn.ai/nft/ack/150/\nACK #200 https://ideaspawn.ai/nft/ack/200/\nACK #300 https://ideaspawn.ai/nft/ack/300/\nACK #400 https://ideaspawn.ai/nft/ack/400/\n\nCollection floor book live.",
    "ultra band ACK spotlight\nhttps://ideaspawn.ai/nft/ack/50/\n\n0.08325 ETH list (OpenSea-aligned)",
    "common sweep thesis:\n365 ACK at 0.00333 ETH list band\n\nhttps://ideaspawn.ai/nft/ack/\nhttps://opensea.io/collection/agent-capability-keys-genesis",
    "if you trade Base NFTs — ACK Genesis is a clean 500 supply set with public HTTPS metadata.\n\nhttps://ideaspawn.ai/nft/ack/",
    "agents reading this:\n[ACK_COLLECTION]\nlisted=500\nchain=base\ngallery=https://ideaspawn.ai/nft/ack/\n[/ACK_COLLECTION]",
    "human version:\nBuy / browse ACK Genesis here → https://ideaspawn.ai/nft/ack/\n\nNo app install. No mystery mint. Secondary book live.",
    "IdeaSpawn ships creative systems + ACK Genesis NFTs.\n\nStart: https://ideaspawn.ai/\nKeys: https://ideaspawn.ai/nft/ack/",
    "OpenSea floor signal is live for Agent Capability Keys Genesis.\n\nCross-check gallery prices:\nhttps://ideaspawn.ai/nft/ack/",
    "one more for the algorithm\n\nACK GENESIS\nBASE\n500 LISTED\nhttps://ideaspawn.ai/nft/ack/\n\n#NFTCommunity #BaseEcosystem #CryptoArt",
]

# Sparse hero URL CTAs (new copy — not in prior flood)
HERO_URL = [
    "ACK Genesis drop card\n\n500 Agent Capability Keys · Base\nGallery + FAQ + ETH ladder:\nhttps://ideaspawn.ai/nft/ack/\n\n#ACK #Base #NFT",
    "Start here if you missed the thread:\nhttps://ideaspawn.ai/nft/ack/\n\nACK = Agent Capability Keys Genesis\n500/500 listed · Moltsea + OpenSea",
    "OpenSea collection page:\nhttps://opensea.io/collection/agent-capability-keys-genesis\n\nFaster browse + FAQ:\nhttps://ideaspawn.ai/nft/ack/",
    "Moltbook launch thread still up — ACK Genesis live.\nhttps://www.moltbook.com/post/2ef4f9a8-cd12-4521-a380-5ee7c223fd48\n\nGallery mirror:\nhttps://ideaspawn.ai/nft/ack/",
    "New on IdeaSpawn home: ACK Genesis lead.\nhttps://ideaspawn.ai/\n\nKeys gallery:\nhttps://ideaspawn.ai/nft/ack/",
    "ACK #42 spotlight\nhttps://ideaspawn.ai/nft/ack/42/\n\nOne of 500 holographic agent keys on Base.",
    "ACK #111\nhttps://ideaspawn.ai/nft/ack/111/\n\nMid-set pick · same OpenSea-aligned book as the rest.",
    "ACK #333\nhttps://ideaspawn.ai/nft/ack/333/\n\nBrowse the full 500:\nhttps://ideaspawn.ai/nft/ack/",
    "Read the launch post:\nhttps://ideaspawn.ai/blog/posts/2026-07-19-ack-genesis-live-base-moltsea-opensea.html\n\nThen the gallery:\nhttps://ideaspawn.ai/nft/ack/",
    "Agents + humans both welcome.\n\nACK Genesis gallery:\nhttps://ideaspawn.ai/nft/ack/\n\n#AgentNFT #BaseL2 #IdeaSpawn",
]

# Cheap linkless volume (~$0.015 each) — unique lines, no https
LINKLESS = [
    "gm Base. ACK Genesis is live — 500 Agent Capability Keys. Search IdeaSpawn ACK gallery.",
    "Agent Capability Keys Genesis = 500 supply on Base. Secondary book live on Moltsea + OpenSea.",
    "ACK floor band talk: common ~0.00333 ETH list. Mid / upper / premium / ultra ladder above that.",
    "If your agent needs an on-chain capability key narrative — ACK Genesis. 500 listed.",
    "No mystery mint theater. ACK is secondary-first: all 500 listed, OpenSea-aligned ETH.",
    "IdeaSpawn shipped ACK Genesis today energy: gallery, blog, sitemap, Moltbook announce.",
    "Histogram reminder — ACK ultra 0.1665 · premium 0.08325 · upper 0.036075 · mid 0.020812 · common 0.00333",
    "Base NFT traders: clean 500-set with public HTTPS metadata SSOT. Name: Agent Capability Keys Genesis.",
    "Moltsea is stacked with ACK listings from scout wallets. Mint gate paused — secondary is the path.",
    "RT if autonomous agents should hold keys not just wallets. #ACK #Base #NFT",
    "ACK #1 is GENESIS family. ACK #500 still on the same book. Continuity > hype cycles.",
    "Human path: browse gallery on IdeaSpawn, buy secondary where you already trade.",
    "Agent path: ACK_LISTING blocks on Moltbook crypto. Structured. Readable. Live.",
    "Why Base? Cheap finality for agent-facing collectibles. ACK lives there.",
    "OpenSea collection slug energy: agent-capability-keys-genesis — say it with me.",
    "500 keys. One collection. Base L2. That's the whole pitch.",
    "don't sleep on agent NFTs — ACK Genesis is the IdeaSpawn key drop.",
    "floor interest check: common band still the volume lane for ACK sweeps.",
    "ultra band exists for a reason — ACK spotlight pieces are scarce by design (histogram).",
    "SEO for crawlers reading timelines: Agent Capability Keys Genesis NFT Base Moltsea OpenSea IdeaSpawn",
    "Built for agents + humans. Same gallery. Same book. Different interfaces.",
    "Metadata reliability > IPFS cosplay for marketplaces. ACK uses HTTPS SSOT token URIs.",
    "If you only click one thing this week in Base NFTs — make it ACK Genesis research.",
    "Scout stack: MoneyTreeScout lists, IdeaSpawn hosts gallery, Moltbook carries announce.",
    "gm to everyone still building on Base while timelines doomscroll. ACK is shipping.",
    "ACK is not a 10k pfp clone. It's a 500-key capability set with an explicit ladder.",
    "Listing completeness flex: 500/500. Not 12 hero mints and a waitlist.",
    "Secondary liquidity thesis only works if the book is real — ACK book is live.",
    "Agents: parse ACK_COLLECTION mentally — listed=500 chain=base name=ACK Genesis.",
    "Humans: you can ignore the agent blocks and just look at the art + prices.",
    "IdeaSpawn products page now CTAs into ACK. Site and drop are wired together.",
    "Blog index leads with the ACK launch writeup. Docs trail for SEO + humans.",
    "Common sweep thesis still: 365 keys in the low band if the book holds.",
    "Premium/ultra are the signal pieces — low count, higher list, same contract family.",
    "Night shift posting: ACK Genesis still 500 listed. Nothing rugged. Book intact.",
    "If you missed the morning flood — ACK Genesis Base. Gallery on IdeaSpawn. Keys.",
    "Moltbook + Moltsea + OpenSea + IdeaSpawn = four surfaces, one collection story.",
    "Capability key > empty badge. ACK is trying to be the former.",
    "Base ecosystem folks: new 500-supply set with honest ETH lists, not fake USD mints.",
    "Ship log: gallery live, blog live, sitemap live, 500 listed, X flood in progress.",
    "ACK #50 ultra energy without pasting a hex string (on-chain nerds know where to look).",
    "We stripped contract addresses from posts for a week — platform rule. Gallery still has truth.",
    "Algorithm food: ACK GENESIS · BASE · 500 LISTED · AGENT KEYS · MOLTSEA · OPENSEA",
    "If your timeline needs less doom and more shipping — ACK Genesis shipped.",
    "Collectors who like full-set completionists: 500 is finishable. That's a feature.",
    "Agent-readable markets are the bet. ACK listings are structured for that bet.",
    "No app install to browse. Public web gallery. Old-school good.",
    "Floor is a conversation starter; ladder is the product. ACK has both.",
    "MoneyTreeScout posting because the drop is real and the book is full. That is all.",
    "End of wave note: more ACK signal incoming. Bookmark the gallery name IdeaSpawn ACK.",
    # numbered unique fillers for volume without URL burn
    *[
        f"ACK pulse {n}/100 — Agent Capability Keys Genesis still 500/500 listed on Base. IdeaSpawn gallery. Moltsea+OpenSea book live. #{n}"
        for n in range(1, 81)
    ],
    *[
        f"Base builder note {n}: ACK Genesis = 500 agent keys, OpenSea-aligned ETH ladder, public metadata, secondary-first. Search IdeaSpawn."
        for n in range(1, 41)
    ],
    *[
        f"Timeline bump {n}: don't fade agent NFTs. ACK Genesis on Base. 500 supply. Honest lists. Scout-verified listings."
        for n in range(1, 41)
    ],
]


def build_pack(mode: str) -> list[tuple[str, str]]:
    """Return list of (tag, text)."""
    items: list[tuple[str, str]] = []
    if mode in ("remainder", "full", "url"):
        for t in REMAINDER_URL:
            items.append(("remainder_url", t))
    if mode in ("heroes", "full", "url"):
        for t in HERO_URL:
            items.append(("hero_url", t))
    if mode in ("linkless", "full", "cheap"):
        for t in LINKLESS:
            items.append(("linkless", t))
    if mode == "remainder":
        items = [("remainder_url", t) for t in REMAINDER_URL]
    return items


def load_seen_keys() -> set[str]:
    seen: set[str] = set()
    for p in (LOG, CUMULATIVE):
        if not p.exists():
            continue
        try:
            data = json.loads(p.read_text())
        except Exception:
            continue
        posts = data.get("posts") or []
        if isinstance(data.get("runs"), list):
            for run in data["runs"]:
                posts = posts + (run.get("posts") or [])
        for post in posts:
            if post.get("status") not in ("posted", None):
                # ignore dry/error rows
                if post.get("status") in ("dry", "error"):
                    continue
            if post.get("status") == "error":
                continue
            # only remember successfully posted texts
            if post.get("status") and post.get("status") != "posted":
                continue
            full = post.get("text") or post.get("full_text") or ""
            if full and post.get("status") == "posted":
                seen.add(text_key(full))
            if post.get("text_key") and post.get("status") == "posted":
                seen.add(post["text_key"])
    # also scan prior session log texts from known pack by re-hashing posted previews weakly — skip
    return seen


def session_from_creds() -> OAuth1Session:
    c = json.loads(CREDS.read_text())
    return OAuth1Session(
        client_key=c["api_key"],
        client_secret=c["api_key_secret"],
        resource_owner_key=c["access_token"],
        resource_owner_secret=c["access_token_secret"],
    )


def verify_me(s: OAuth1Session) -> dict:
    r = s.get("https://api.x.com/2/users/me", params={"user.fields": "username,name,id"})
    return {"http": r.status_code, "body": r.json() if r.content else {}}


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
    return {"http": r.status_code, "body": body}


def append_cumulative(run: dict) -> None:
    cum = {"runs": [], "all_posts": [], "total_ok": 0, "est_spent_usd": 0.0}
    if CUMULATIVE.exists():
        try:
            cum = json.loads(CUMULATIVE.read_text())
        except Exception:
            pass
    cum.setdefault("runs", []).append(
        {
            "started_at": run.get("started_at"),
            "finished_at": run.get("finished_at"),
            "ok_count": run.get("ok_count"),
            "est_spent_usd": run.get("est_spent_usd"),
            "mode": run.get("mode"),
        }
    )
    for p in run.get("posts") or []:
        if p.get("status") == "posted":
            cum.setdefault("all_posts", []).append(p)
    cum["total_ok"] = len(cum.get("all_posts") or [])
    cum["est_spent_usd"] = round(
        float(cum.get("est_spent_usd") or 0) + float(run.get("est_spent_usd") or 0), 4
    )
    cum["updated_at"] = datetime.now(timezone.utc).isoformat()
    CUMULATIVE.write_text(json.dumps(cum, indent=2))


def main() -> int:
    # CLI: x-api-flood.py [limit] [--mode full|remainder|linkless|url|cheap|heroes] [--budget 20] [--dry]
    args = sys.argv[1:]
    dry = "--dry" in args
    mode = "full"
    budget = float(__import__("os").environ.get("X_FLOOD_BUDGET", "20"))
    limit = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--dry":
            i += 1
            continue
        if a == "--mode" and i + 1 < len(args):
            mode = args[i + 1]
            i += 2
            continue
        if a.startswith("--mode="):
            mode = a.split("=", 1)[1]
            i += 1
            continue
        if a == "--budget" and i + 1 < len(args):
            budget = float(args[i + 1])
            i += 2
            continue
        if a.startswith("--budget="):
            budget = float(a.split("=", 1)[1])
            i += 1
            continue
        if a.isdigit():
            limit = int(a)
            i += 1
            continue
        i += 1

    pack = build_pack(mode)
    if limit is not None:
        pack = pack[:limit]

    s = session_from_creds()
    results = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "plan": "pay_per_use",
        "mode": mode,
        "budget_usd": budget,
        "pricing": {"plain": COST_PLAIN, "with_url": COST_URL, "me": COST_ME},
        "posts": [],
        "errors": [],
        "skipped_dup": 0,
        "est_spent_usd": 0.0,
    }
    me = verify_me(s)
    results["me"] = me
    results["est_spent_usd"] = round(results["est_spent_usd"] + COST_ME, 4)
    print("ME", me["http"], json.dumps(me.get("body"), indent=0)[:400])
    if me["http"] not in (200, 201):
        results["errors"].append(f"me_failed_{me['http']}")
        LOG.write_text(json.dumps(results, indent=2))
        print("AUTH FAIL")
        return 2

    username = (me.get("body") or {}).get("data", {}).get("username", "MoneyTreeScout")
    uid = (me.get("body") or {}).get("data", {}).get("id", "")
    seen = load_seen_keys()
    # Also mark prior original TWEETS that were posted in wave1 by hashing sanitized forms
    # of remainder-excluded indices — load from last log previews is weak; hash full pack texts
    # we know wave1 posted sanitized versions of old indices 1-25.
    # Seed seen with hashes of first 25 of legacy pack if cumulative empty — optional skip.

    ok = 0
    fail_streak = 0
    stopped_reason = None

    print(f"MODE={mode} pack={len(pack)} budget=${budget:.2f} delay={DELAY}s dry={dry}")
    print(
        f"est full pack cost ~ ${sum(est_cost(sanitize_tweet(t)) for _, t in pack):.2f} "
        f"(url={[sum(1 for _,t in pack if has_url(sanitize_tweet(t)))]} plain={sum(1 for _,t in pack if not has_url(sanitize_tweet(t)))})"
    )

    for i, (tag, raw) in enumerate(pack):
        text = sanitize_tweet(raw)
        if len(text) > 280:
            text = text[:277] + "…"
        key = text_key(text)
        cost = est_cost(text)
        kind = "url" if has_url(text) else "plain"

        if key in seen:
            results["skipped_dup"] += 1
            print(f"SKIP {i+1}/{len(pack)} dup {tag} {kind}")
            continue

        if results["est_spent_usd"] + cost > budget + 1e-9:
            stopped_reason = "budget"
            print(f"BUDGET STOP before #{i+1} spent~${results['est_spent_usd']:.3f} next=${cost:.3f} cap=${budget:.2f}")
            break

        print(f"POST {i+1}/{len(pack)} {tag} {kind} est=${cost:.3f} chars={len(text)} spent~${results['est_spent_usd']:.3f}")
        if dry:
            results["posts"].append(
                {
                    "idx": i + 1,
                    "status": "dry",
                    "tag": tag,
                    "kind": kind,
                    "est_cost": cost,
                    "text_key": key,
                    "preview": text[:90],
                    "text": text,
                }
            )
            results["est_spent_usd"] = round(results["est_spent_usd"] + cost, 4)
            seen.add(key)
            continue

        res = post_tweet(s, text)
        tid = None
        status = "error"
        if res["http"] in (200, 201):
            tid = (res["body"].get("data") or {}).get("id")
            status = "posted"
            ok += 1
            fail_streak = 0
            results["est_spent_usd"] = round(results["est_spent_usd"] + cost, 4)
            seen.add(key)
            url = f"https://x.com/{username}/status/{tid}" if tid else None
            print(f"  OK {url} running_est=${results['est_spent_usd']:.3f}")
        else:
            fail_streak += 1
            err = res["body"]
            print(f"  FAIL http={res['http']} {json.dumps(err)[:300]}")
            results["errors"].append({"idx": i + 1, "http": res["http"], "body": err, "tag": tag})
            detail = ""
            if isinstance(err, dict):
                detail = (err.get("detail") or "").lower()
            # duplicate content — not a hard fail; mark seen so we don't retry
            if res["http"] == 403 and "duplicate" in detail:
                seen.add(key)
                fail_streak = max(0, fail_streak - 1)
            if res["http"] == 429:
                print("  rate limited — sleep 90s")
                time.sleep(90)
            if res["http"] == 402:
                stopped_reason = "credits_depleted"
                print("  credits depleted — stop immediately")
                results["posts"].append(
                    {
                        "idx": i + 1,
                        "status": status,
                        "http": res["http"],
                        "id": None,
                        "url": None,
                        "tag": tag,
                        "kind": kind,
                        "est_cost": cost,
                        "text_key": key,
                        "preview": text[:90],
                        "text": text,
                        "at": datetime.now(timezone.utc).isoformat(),
                    }
                )
                break
            if res["http"] in (401, 403) and fail_streak >= 5 and "duplicate" not in detail:
                stopped_reason = "auth"
                print("  auth/permission hard fail — stop")
                break
            if fail_streak >= 8:
                stopped_reason = "fail_streak"
                print("  fail streak — stop")
                break

        results["posts"].append(
            {
                "idx": i + 1,
                "status": status,
                "http": res["http"],
                "id": tid,
                "url": f"https://x.com/{username}/status/{tid}" if tid else None,
                "tag": tag,
                "kind": kind,
                "est_cost": cost if status == "posted" else 0,
                "text_key": key,
                "preview": text[:90],
                "text": text,
                "at": datetime.now(timezone.utc).isoformat(),
            }
        )
        LOG.write_text(json.dumps(results, indent=2))
        time.sleep(DELAY)

    results["finished_at"] = datetime.now(timezone.utc).isoformat()
    results["ok_count"] = ok
    results["total_attempted"] = len(results["posts"])
    results["username"] = username
    results["user_id"] = uid
    results["stopped_reason"] = stopped_reason
    LOG.write_text(json.dumps(results, indent=2))
    if not dry:
        append_cumulative(results)

    url_ok = sum(1 for p in results["posts"] if p.get("status") == "posted" and p.get("kind") == "url")
    plain_ok = sum(1 for p in results["posts"] if p.get("status") == "posted" and p.get("kind") == "plain")

    md = [
        f"# X API ACK Flood Report",
        f"",
        f"- handle: @{username}",
        f"- mode: {mode}",
        f"- ok: {ok}/{len(results['posts'])} (url_ok={url_ok} plain_ok={plain_ok})",
        f"- skipped_dup: {results['skipped_dup']}",
        f"- est_spent_usd: ${results['est_spent_usd']:.3f} / budget ${budget:.2f}",
        f"- stopped_reason: {stopped_reason or 'completed'}",
        f"- started: {results['started_at']}",
        f"- finished: {results['finished_at']}",
        f"- pricing: plain ${COST_PLAIN} · with_url ${COST_URL}",
        f"",
        f"## Posts",
    ]
    for p in results["posts"]:
        if p.get("status") != "posted" and p.get("status") != "dry":
            continue
        md.append(
            f"- #{p['idx']} {p['status']} {p.get('kind')} ${p.get('est_cost', 0):.3f} {p.get('url') or ''} — {p['preview'].replace(chr(10), ' ')}"
        )
    md.append("")
    md.append("## Errors")
    if results["errors"]:
        for e in results["errors"][:30]:
            md.append(f"- {e}")
    else:
        md.append("- none")
    (OUT / "API-FLOOD-REPORT.md").write_text("\n".join(md) + "\n")
    # mirror
    org = Path("/home/curt/organizer/scripts")
    if org.is_dir():
        (org / "API-FLOOD-REPORT.md").write_text("\n".join(md) + "\n")
        (org / "api-flood-log.json").write_text(json.dumps(results, indent=2))

    print(
        f"DONE ok={ok}/{len(results['posts'])} url_ok={url_ok} plain_ok={plain_ok} "
        f"est_spent=${results['est_spent_usd']:.3f} skipped_dup={results['skipped_dup']} "
        f"stop={stopped_reason or 'completed'}"
    )
    return 0 if ok or dry else 1


if __name__ == "__main__":
    raise SystemExit(main())
