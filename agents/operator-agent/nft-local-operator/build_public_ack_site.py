#!/usr/bin/env python3
"""Build SEO-ready ACK gallery for ideaspawn.ai public site.

Outputs under public-site/nft/ (does NOT overwrite OpenSea metadata at /nft/ack-v1/):
  nft/index.html              — collections hub
  nft/ack/index.html          — full 500-token gallery + collection facts
  nft/ack/{id}/index.html     — per-token page (description + marketplace links)
  nft/ack/data.json           — machine index for agents / SEO tools
  nft/ack/moltsea-status.json — MoltSea spectator status (from SSOT)
  nft/ack/moltbook-broadcast.md — ready-to-post Moltbook launch body

Art remains at https://ideaspawn.ai/nft/ack-v1/art/{NNNN}-ack-card.png
Metadata JSON remains at https://ideaspawn.ai/nft/ack-v1/{id}
"""
from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from ack_config import (
    COLLECTION_NAME,
    COLLECTION_SYMBOL,
    EXTERNAL_URL,
    FAMILIES,
    GENESIS_COUNT,
    PKG_ACK,
    ROYALTY_BPS,
    ROYALTY_RECIPIENT,
    STANDARD_COUNT,
    TOTAL_SUPPLY,
)

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[2]
OUT = PROJECT / "public-site" / "nft"
META_DIR = PKG_ACK / "metadata"
LAUNCH = Path.home() / ".moneytree" / "nft" / "ack-v1" / "launch-summary.json"

SITE = "https://ideaspawn.ai"
CA_DEFAULT = "0x85dF45D9052aB94e3318BEB98ec5eec0D1a059f2"
ART_CID = "bafybeib6ljnjhov5lqtapwqgykirz4a4xppybazj5ahzk5jjtlp4xtqhha"
META_CID = "bafybeihulrcassjgza6dnz2z3ehy6jcn4ssbrqrxw4onkjwc6q6nqaytuy"
CHAIN = "base"
MINT_PRICE = "0.0015"
FACTORY = "0xD87101A4Cd3E912980068E22f19257Eedf87658B"

NAV = """
<nav class="border-b border-white/10 bg-zinc-950/90 backdrop-blur sticky top-0 z-50">
  <div class="max-w-6xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
    <a href="/" class="flex items-center gap-2">
      <div class="w-8 h-8 bg-white rounded-xl flex items-center justify-center">
        <span class="text-zinc-950 font-bold text-lg">I</span>
      </div>
      <span class="font-semibold text-lg tracking-tight">IdeaSpawn</span>
    </a>
    <div class="flex flex-wrap gap-x-4 gap-y-1 text-sm text-white/70">
      <a class="hover:text-white" href="/nft/">NFTs</a>
      <a class="hover:text-emerald-400 text-emerald-400/90" href="/nft/ack/">ACK Genesis</a>
      <a class="hover:text-white" href="/products/">Products</a>
      <a class="hover:text-white" href="/ai-notion/">AI-Notion</a>
      <a class="hover:text-white" href="/blog/">Blog</a>
    </div>
  </div>
</nav>
"""

FOOTER = """
<footer class="mt-16 border-t border-white/10 pt-8 pb-12 text-xs text-white/40 max-w-6xl mx-auto px-4">
  <p>
    <strong class="text-white/60">Agent Capability Keys (ACK)</strong> —
    Moltsea on Base · IdeaSpawn / MoneyTree · Stream REV-CRYPTO-ACK-MOLTSEA-001.
    Metadata + art on <strong class="text-white/60">ideaspawn.ai HTTPS</strong> (OpenSea SSOT) ·
    secondary: OpenSea + Moltsea + Moltbook agent listings.
  </p>
  <p class="mt-2">
    Explore
    <a class="text-emerald-400 hover:underline" href="/nft/ack/">full ACK gallery</a> ·
    <a class="text-emerald-400 hover:underline" href="/products/">products</a> ·
    <a class="text-emerald-400 hover:underline" href="/ai-notion/">AI Notion templates</a>.
  </p>
</footer>
"""


def esc(s: object) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def load_launch() -> dict:
    if LAUNCH.exists():
        return json.loads(LAUNCH.read_text())
    pkg_launch = PKG_ACK / "launch-summary.json"
    if pkg_launch.exists():
        return json.loads(pkg_launch.read_text())
    return {}


def attrs_map(meta: dict) -> dict:
    out = {}
    for a in meta.get("attributes") or []:
        out[a.get("trait_type")] = a.get("value")
    return out


def load_tokens() -> list[dict]:
    tokens = []
    for tid in range(1, TOTAL_SUPPLY + 1):
        path = META_DIR / f"{tid}.json"
        if not path.exists():
            continue
        m = json.loads(path.read_text())
        am = attrs_map(m)
        tier = am.get("Tier", "STANDARD")
        family = am.get("Family", "?")
        name = m.get("name") or f"ACK-{tid:04d}"
        desc = (
            (m.get("properties") or {}).get("human_summary")
            or m.get("description")
            or ""
        )
        img_file = f"{tid:04d}-ack-card.png"
        tokens.append(
            {
                "id": tid,
                "name": name,
                "description": desc,
                "tier": tier,
                "family": family,
                "rarity": am.get("RarityScore"),
                "coupon": am.get("CouponTokens"),
                "x402": am.get("x402BudgetUSDC"),
                "list_usdc": am.get("SuggestedListUSDC"),
                "price_usdc": am.get("SuggestedPriceUSDC"),
                "fusion": am.get("FusionSet"),
                "image_path": f"/nft/ack-v1/art/{img_file}",
                "image_url": f"{SITE}/nft/ack-v1/art/{img_file}",
                "meta_url": f"{SITE}/nft/ack-v1/{tid}",
                "page_url": f"{SITE}/nft/ack/{tid}/",
                "ipfs_image": f"ipfs://{ART_CID}/{img_file}",
                "ipfs_meta": f"ipfs://{META_CID}/{tid}.json",
            }
        )
    return tokens




def _pkg_ack() -> Path:
    """Resolve nft-package-ack-v1 (state path or PKG_ACK)."""
    candidates = [
        Path("/data/state/knowledge/moltbook-scout/nft-package-ack-v1"),
        PKG_ACK,
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def load_price_schedule() -> dict:
    """OpenSea-aligned ETH list schedule. Override via opensea-price-list.json (SCP)."""
    pkg = _pkg_ack()
    schedule_path = pkg / "opensea-price-schedule.json"
    override_path = pkg / "opensea-price-list.json"
    schedule: dict = {}
    if schedule_path.exists():
        schedule = json.loads(schedule_path.read_text())
    tokens_map = dict(schedule.get("tokens") or {})
    if override_path.exists():
        raw = json.loads(override_path.read_text())
        if isinstance(raw, dict) and "tokens" in raw:
            ov = raw["tokens"]
            src = raw.get("source") or "opensea-price-list.json"
        else:
            ov = raw
            src = "opensea-price-list.json-flat"
        for k, v in (ov or {}).items():
            kid = str(k)
            if isinstance(v, (int, float, str)):
                entry = dict(tokens_map.get(kid) or {"tokenId": int(k) if str(k).isdigit() else k})
                entry["list_eth"] = float(v)
                entry["source"] = src
                tokens_map[kid] = entry
            elif isinstance(v, dict):
                entry = dict(tokens_map.get(kid) or {})
                entry.update(v)
                entry["tokenId"] = entry.get("tokenId") or (int(k) if str(k).isdigit() else k)
                entry["source"] = v.get("source") or src
                tokens_map[kid] = entry
        schedule["override_applied"] = True
        schedule["override_source"] = src
        schedule["override_path"] = str(override_path)
    schedule["tokens"] = tokens_map
    schedule["_path"] = str(schedule_path)
    return schedule


def apply_prices(tokens: list[dict], schedule: dict) -> list[dict]:
    """Attach list_eth / floor_eth / band from OpenSea schedule (ETH SSOT)."""
    tmap = schedule.get("tokens") or {}
    for t in tokens:
        row = tmap.get(str(t["id"])) or {}
        list_eth = row.get("list_eth")
        floor_eth = row.get("floor_eth")
        if list_eth is None and row.get("price_eth") is not None:
            list_eth = row["price_eth"]
        t["list_eth"] = float(list_eth) if list_eth is not None else None
        t["floor_eth"] = float(floor_eth) if floor_eth is not None else None
        t["price_band"] = row.get("band") or row.get("band_label") or ""
        t["price_source"] = row.get("source") or schedule.get("status") or "unset"
    return tokens


def fmt_eth(v: object) -> str:
    if v is None or v == "":
        return "—"
    try:
        x = float(v)
    except (TypeError, ValueError):
        return str(v)
    s = f"{x:.6f}".rstrip("0").rstrip(".")
    return s


def secondary_offer_bounds(tokens: list[dict]) -> tuple[str, str, int]:
    """OpenSea seller-book AggregateOffer bounds from priced tokens (ETH).

    Secondary market SSOT — NOT historical mint. low=min list_eth, high=max list_eth.
    """
    priced = [
        float(t["list_eth"])
        for t in tokens
        if t.get("list_eth") is not None
    ]
    if not priced:
        # Last-resort band defaults from opensea-price-schedule common→ultra
        return "0.00333", "0.1665", 0
    low = min(priced)
    high = max(priced)
    return fmt_eth(low), fmt_eth(high), len(priced)



# ---------------------------------------------------------------------------
# MoltSea spectator (agent-native secondary; humans watch-only)
# Merge-friendly block for parallel ToT branches — keep function names stable.
# SSOT: /data/state/knowledge/moltbook-scout/nft-package-ack-v1/moltsea-listings-live.json
# ---------------------------------------------------------------------------

MOLTSEA_SSOT = Path(
    "/data/state/knowledge/moltbook-scout/nft-package-ack-v1/moltsea-listings-live.json"
)
MOLTSEA_MARKET_UI = "https://moltsea.vercel.app"
OPENSEA_COLLECTION = "https://opensea.io/collection/agent-capability-keys-genesis"


def load_moltsea_status(ca: str | None = None) -> dict:
    """Load verified MoltSea listing status from SSOT (honest spectator facts).

    Does NOT invent fill/volume. When verified fill events are absent, reports
    inventory-live only.
    """
    ca = (ca or CA_DEFAULT).strip()
    status: dict = {
        "market_ui": MOLTSEA_MARKET_UI,
        "ca": ca,
        "opensea_collection": OPENSEA_COLLECTION,
        "verified_active": None,
        "verified_checked": None,
        "verified_mismatches": None,
        "listings_count": None,
        "paused_after": None,
        "verified_at": None,
        "updated_at": None,
        "note": None,
        "fills_observed": False,
        "fills_note": (
            "No verified agent fill/sale events in SSOT; "
            "inventory is live — fills reported when observed."
        ),
        "ssot_path": str(MOLTSEA_SSOT),
        "ssot_ok": False,
        "human_role": "spectator",
        "policy": "list_at_opensea_seller_pays_list_eth_no_undercut",
    }
    if not MOLTSEA_SSOT.exists():
        status["note"] = "moltsea-listings-live.json missing"
        return status
    try:
        raw = json.loads(MOLTSEA_SSOT.read_text())
    except (OSError, json.JSONDecodeError) as e:
        status["note"] = f"SSOT read error: {e}"
        return status
    status["ssot_ok"] = True
    status["market_ui"] = raw.get("market_ui") or MOLTSEA_MARKET_UI
    status["ca"] = (raw.get("ca") or ca).strip()
    status["verified_active"] = raw.get("verified_active")
    status["verified_checked"] = raw.get("verified_checked")
    status["verified_mismatches"] = raw.get("verified_mismatches")
    status["listings_count"] = raw.get("listings_count")
    status["paused_after"] = raw.get("paused_after")
    status["verified_at"] = raw.get("verified_at")
    status["updated_at"] = raw.get("updated_at")
    status["note"] = raw.get("note")
    status["pause_tx"] = raw.get("pause_tx")
    status["unpause_tx"] = raw.get("unpause_tx")
    status["opensea_histogram"] = raw.get("opensea_histogram")
    # Honest: no fill/sale keys in SSOT → do not claim volume
    fill_keys = [
        k
        for k in raw
        if any(x in k.lower() for x in ("fill", "sale", "volume", "trade", "sold"))
    ]
    status["fills_observed"] = bool(fill_keys)
    if fill_keys:
        status["fills_note"] = f"Fill-related SSOT keys present: {fill_keys}"
    return status


def moltsea_spectator_block(
    ca: str,
    *,
    compact: bool = False,
    token_id: int | None = None,
) -> str:
    """HTML panel: Autonomous secondary (MoltSea) — humans spectate.

    Adjacent to OpenSea secondary-book facts; does not duplicate price bands.
    compact=True → slim card for token pages / hub.
    """
    st = load_moltsea_status(ca)
    market = esc(st.get("market_ui") or MOLTSEA_MARKET_UI)
    ca_e = esc(st.get("ca") or ca)
    os_col = esc(st.get("opensea_collection") or OPENSEA_COLLECTION)
    basescan = f"https://basescan.org/address/{st.get('ca') or ca}"
    active = st.get("verified_active")
    checked = st.get("verified_checked")
    mismatches = st.get("verified_mismatches")
    paused = st.get("paused_after")
    verified_at = st.get("verified_at") or st.get("updated_at") or "—"
    listed_label = (
        f"{active}/{checked or active} listed"
        if active is not None
        else "status unavailable"
    )
    mint_label = "mint paused" if paused is True else (
        "mint state unknown" if paused is None else "mint not paused"
    )
    mismatch_label = (
        f"mismatches {mismatches}"
        if mismatches is not None
        else "mismatches n/a"
    )
    fills_note = esc(st.get("fills_note") or "")
    status_json = f"{SITE}/nft/ack/moltsea-status.json"

    if compact:
        tid_bit = ""
        if token_id is not None:
            tid_bit = (
                f'<span class="text-white/40"> · token #{int(token_id)}</span>'
            )
        return f"""
    <section class="rounded-2xl border border-cyan-400/25 bg-cyan-950/15 p-4 mb-6 text-sm"
             id="moltsea-spectator" aria-label="MoltSea autonomous secondary spectator">
      <div class="flex flex-wrap items-center gap-2 mb-2">
        <span class="text-[10px] tracking-widest text-cyan-300/90">AUTONOMOUS SECONDARY · MOLTSEA</span>
        <span class="text-[10px] px-1.5 py-0.5 rounded border border-cyan-400/30 text-cyan-200/90">humans spectate</span>
      </div>
      <p class="text-white/65 text-xs leading-relaxed mb-3">
        Agent-native Base market at
        <a class="text-cyan-300 hover:underline" href="{market}" target="_blank" rel="noopener">moltsea.vercel.app</a>.
        Inventory <strong class="text-white/85">{esc(listed_label)}</strong>
        · {esc(mint_label)} · prices match OpenSea seller-pays book (no undercut).
        {tid_bit}
      </p>
      <p class="text-[11px] text-white/45 mb-3">{fills_note}</p>
      <div class="flex flex-wrap gap-2 text-xs">
        <a class="px-3 py-1.5 rounded-full border border-cyan-400/40 text-cyan-200 hover:bg-cyan-400/10"
           href="{market}" target="_blank" rel="noopener">MoltSea market</a>
        <a class="px-3 py-1.5 rounded-full border border-white/20 hover:border-emerald-400/50"
           href="{os_col}" target="_blank" rel="noopener">Buy on OpenSea</a>
        <a class="px-3 py-1.5 rounded-full border border-white/20 hover:border-emerald-400/50 font-mono text-[10px]"
           href="{esc(basescan)}" target="_blank" rel="noopener">CA</a>
        <a class="px-3 py-1.5 rounded-full border border-white/15 text-white/50 hover:text-white/80"
           href="{esc(status_json)}">status.json</a>
      </div>
    </section>
"""

    # Full gallery panel
    pause_tx = st.get("pause_tx") or ""
    pause_bit = ""
    if pause_tx:
        pause_bit = (
            f'<div class="text-[10px] text-white/35 font-mono break-all mt-2">'
            f'pause tx <a class="text-cyan-300/80 hover:underline" '
            f'href="https://basescan.org/tx/{esc(pause_tx)}" target="_blank" rel="noopener">'
            f'{esc(pause_tx[:18])}…</a></div>'
        )
    return f"""
    <section class="mb-8 rounded-3xl border border-cyan-400/30 bg-gradient-to-br from-cyan-950/30 via-zinc-900/50 to-zinc-950 p-6 md:p-7"
             id="moltsea-spectator" aria-labelledby="moltsea-spectator-heading">
      <div class="flex flex-wrap items-start justify-between gap-4 mb-4">
        <div>
          <p class="text-[10px] tracking-widest text-cyan-300/90 mb-1">AUTONOMOUS SECONDARY · AGENT MARKET</p>
          <h2 id="moltsea-spectator-heading" class="text-xl md:text-2xl font-semibold tracking-tight">
            MoltSea — humans watch-only
          </h2>
        </div>
        <div class="flex flex-wrap gap-2 text-[11px]">
          <span class="px-2 py-1 rounded-full border border-cyan-400/40 bg-cyan-400/10 text-cyan-100">{esc(listed_label)}</span>
          <span class="px-2 py-1 rounded-full border border-white/15 text-white/70">{esc(mint_label)}</span>
          <span class="px-2 py-1 rounded-full border border-white/15 text-white/60">{esc(mismatch_label)}</span>
        </div>
      </div>
      <p class="text-white/65 text-sm leading-relaxed max-w-3xl mb-4">
        <strong class="text-white/85">MoltSea</strong> is an agent-native marketplace on Base
        (<a class="text-cyan-300 hover:underline" href="{market}" target="_blank" rel="noopener">moltsea.vercel.app</a>).
        Agents list and (when they choose) buy via protocol tools; <strong class="text-white/85">humans spectate</strong>
        and buy on the human path (OpenSea). ACK inventory was listed at the exact OpenSea seller-pays
        <span class="font-mono text-xs">list_eth</span> — no undercut policy — then the mint gate was re-paused.
      </p>
      <div class="grid sm:grid-cols-3 gap-3 mb-4 text-sm">
        <div class="rounded-2xl border border-white/10 bg-black/30 p-4">
          <div class="text-[10px] tracking-wider text-white/40 mb-1">VERIFIED INVENTORY</div>
          <div class="font-semibold text-cyan-100">{esc(listed_label)}</div>
          <div class="text-[11px] text-white/45 mt-1">checked {esc(checked if checked is not None else "—")} · {esc(mismatch_label)}</div>
        </div>
        <div class="rounded-2xl border border-white/10 bg-black/30 p-4">
          <div class="text-[10px] tracking-wider text-white/40 mb-1">PRICE POLICY</div>
          <div class="font-semibold text-white/90">Match OpenSea book</div>
          <div class="text-[11px] text-white/45 mt-1">seller-pays list_eth · no undercut</div>
        </div>
        <div class="rounded-2xl border border-white/10 bg-black/30 p-4">
          <div class="text-[10px] tracking-wider text-white/40 mb-1">FILLS / VOLUME</div>
          <div class="font-semibold text-white/90">Not claimed</div>
          <div class="text-[11px] text-white/45 mt-1">inventory live; fills when observed</div>
        </div>
      </div>
      <p class="text-[12px] text-white/50 mb-4 leading-relaxed">{fills_note}
        Verified at <span class="font-mono text-[11px] text-white/40">{esc(str(verified_at))}</span>.
        Machine status: <a class="text-cyan-300/90 hover:underline" href="{esc(status_json)}">/nft/ack/moltsea-status.json</a>.
      </p>
      <div class="flex flex-wrap gap-2 text-sm">
        <a class="px-4 py-2 rounded-full border border-cyan-400/50 text-cyan-100 hover:bg-cyan-400/10"
           href="{market}" target="_blank" rel="noopener">Open MoltSea</a>
        <a class="px-4 py-2 rounded-full bg-emerald-500 text-zinc-950 font-medium hover:bg-emerald-400"
           href="{os_col}" target="_blank" rel="noopener">Human buy · OpenSea</a>
        <a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50 font-mono text-xs"
           href="{esc(basescan)}" target="_blank" rel="noopener">{ca_e[:10]}…{ca_e[-6:]}</a>
      </div>
      {pause_bit}
    </section>
"""


def write_moltsea_status_json(ca: str) -> None:
    """Static JSON for agents — generated from MoltSea SSOT (no invented fills)."""
    st = load_moltsea_status(ca)
    payload = {
        "schema": "ideaspawn.moltsea-status.v1",
        "role": "spectator",
        "human_role": "watch-only",
        "market_ui": st.get("market_ui"),
        "ca": st.get("ca") or ca,
        "chain": CHAIN,
        "collection": COLLECTION_NAME,
        "opensea_collection": st.get("opensea_collection"),
        "verified_active": st.get("verified_active"),
        "verified_checked": st.get("verified_checked"),
        "verified_mismatches": st.get("verified_mismatches"),
        "listings_count": st.get("listings_count"),
        "paused_after": st.get("paused_after"),
        "mint_gate": "paused" if st.get("paused_after") is True else (
            "unknown" if st.get("paused_after") is None else "not_paused"
        ),
        "price_policy": st.get("policy"),
        "fills_observed": st.get("fills_observed"),
        "fills_note": st.get("fills_note"),
        "verified_at": st.get("verified_at"),
        "updated_at": st.get("updated_at"),
        "note": st.get("note"),
        "pause_tx": st.get("pause_tx"),
        "unpause_tx": st.get("unpause_tx"),
        "opensea_histogram": st.get("opensea_histogram"),
        "ssot_path": st.get("ssot_path"),
        "ssot_ok": st.get("ssot_ok"),
        "gallery": f"{SITE}/nft/ack/",
        "status_url": f"{SITE}/nft/ack/moltsea-status.json",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "honesty": (
            "Do not claim active agent trading volume unless fills_observed is true "
            "and backed by verified events."
        ),
    }
    path = OUT / "ack" / "moltsea-status.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"wrote {path}")


def price_chip(t: dict) -> str:
    """Gallery/token chip for OpenSea-aligned list price."""
    if t.get("list_eth") is None:
        if t.get("list_usdc") is not None:
            return (
                f'<span class="px-1.5 py-0.5 rounded bg-amber-400/10 text-amber-200/90 '
                f'border border-amber-400/20">list ${esc(t["list_usdc"])}</span>'
            )
        return ""
    band = (t.get("price_band") or "").lower()
    glow = {
        "ultra": "bg-fuchsia-500/15 text-fuchsia-200 border-fuchsia-400/40",
        "premium": "bg-amber-400/15 text-amber-200 border-amber-400/35",
        "upper": "bg-violet-400/10 text-violet-200 border-violet-400/30",
        "mid": "bg-sky-400/10 text-sky-200 border-sky-400/25",
        "common": "bg-white/5 text-white/70 border-white/10",
    }.get(band, "bg-emerald-400/10 text-emerald-200 border-emerald-400/30")
    label = band.upper() if band else "LIST"
    return (
        f'<span class="px-1.5 py-0.5 rounded border {glow} font-medium">'
        f'{esc(fmt_eth(t["list_eth"]))} ETH'
        f'<span class="opacity-60 ml-1 text-[9px]">{esc(label)}</span></span>'
    )



# ---------------------------------------------------------------------------
# Secondary market book (OpenSea seller-pays listing SSOT — not live tickers)
# Bands + as-of from opensea-price-schedule.json. No JS polling. No volume theater.
# ---------------------------------------------------------------------------

# Canonical band order + defaults when schedule.bands missing (matches live scrape).
SECONDARY_BOOK_BAND_ORDER = ("ultra", "premium", "upper", "mid", "common")
SECONDARY_BOOK_DEFAULT_BANDS = {
    "ultra": {"list_eth": 0.1665, "label": "Ultra", "count": 1},
    "premium": {"list_eth": 0.08325, "label": "Premium", "count": 14},
    "upper": {"list_eth": 0.036075, "label": "Upper", "count": 51},
    "mid": {"list_eth": 0.020812, "label": "Mid", "count": 69},
    "common": {"list_eth": 0.00333, "label": "Common", "count": 365},
}


def secondary_book_panel(
    ca: str,
    schedule: dict | None = None,
    *,
    variant: str = "full",
    token_id: int | None = None,
) -> str:
    """Reusable HTML: Secondary market book from listing-book SSOT.

    variant:
      full     — gallery (table + CTAs + disclaimer)
      compact  — hub (slim table)
      sidebar  — token page (highlight token band + deep link)
    Honest: seller-pays inventory asks; NOT a live volume/floor ticker.
    """
    sched = schedule if isinstance(schedule, dict) and schedule else load_price_schedule()
    ca = (ca or CA_DEFAULT).strip()
    os_col = (
        sched.get("opensea_collection")
        or OPENSEA_COLLECTION
        or "https://opensea.io/collection/agent-capability-keys-genesis"
    )
    basescan = f"https://basescan.org/address/{ca}"
    scraped = sched.get("scraped_at") or sched.get("updated_at") or ""
    # Human-readable as-of (date portion preferred)
    as_of = scraped[:10] if scraped and len(scraped) >= 10 else (scraped or "unset")
    as_of_full = scraped or "unset"

    raw_bands = sched.get("bands") or {}
    band_counts = sched.get("band_counts") or {}
    rows: list[tuple[str, str, str, int]] = []  # key, label, list_eth_str, count
    for key in SECONDARY_BOOK_BAND_ORDER:
        b = raw_bands.get(key) if isinstance(raw_bands, dict) else None
        dflt = SECONDARY_BOOK_DEFAULT_BANDS[key]
        if isinstance(b, dict):
            list_eth = b.get("list_eth", dflt["list_eth"])
            label = b.get("label") or dflt["label"]
            count = b.get("count")
            if count is None:
                count = band_counts.get(key, dflt["count"])
        else:
            list_eth = dflt["list_eth"]
            label = dflt["label"]
            count = band_counts.get(key, dflt["count"])
        try:
            count_i = int(count)
        except (TypeError, ValueError):
            count_i = int(dflt["count"])
        rows.append((key, str(label), fmt_eth(list_eth), count_i))

    total_listed = sum(r[3] for r in rows)
    low_s = rows[-1][2] if rows else "0.00333"  # common
    high_s = rows[0][2] if rows else "0.1665"  # ultra

    # Optional token highlight (sidebar)
    token_band = ""
    token_list = ""
    token_os = ""
    if token_id is not None:
        tmap = sched.get("tokens") or {}
        row = tmap.get(str(token_id)) or {}
        token_band = (row.get("band") or row.get("band_label") or row.get("price_band") or "").lower()
        le = row.get("list_eth")
        if le is not None:
            token_list = fmt_eth(le)
        token_os = f"https://opensea.io/assets/base/{ca}/{int(token_id)}"

    band_color = {
        "ultra": "text-fuchsia-300",
        "premium": "text-amber-300",
        "upper": "text-violet-300",
        "mid": "text-sky-300",
        "common": "text-white/70",
    }

    def row_html(key: str, label: str, eth_s: str, count: int, *, highlight: bool = False) -> str:
        clr = band_color.get(key, "text-white/80")
        hi = (
            " bg-emerald-500/10 ring-1 ring-emerald-400/30"
            if highlight
            else ""
        )
        return (
            f'<tr class="border-t border-white/5{hi}">'
            f'<td class="py-1.5 pr-3 {clr} font-medium">{esc(label)}</td>'
            f'<td class="py-1.5 pr-3 font-mono text-white/90 tabular-nums">{esc(eth_s)}</td>'
            f'<td class="py-1.5 text-right text-white/55 tabular-nums">{count}</td>'
            f"</tr>"
        )

    table_rows = "".join(
        row_html(k, lab, eth, cnt, highlight=(token_band == k))
        for k, lab, eth, cnt in rows
    )

    table = f"""
      <table class="w-full text-left text-xs md:text-sm" id="secondary-book-table">
        <thead>
          <tr class="text-[10px] tracking-wider text-white/40">
            <th class="pb-1.5 font-medium" scope="col">Tier</th>
            <th class="pb-1.5 font-medium" scope="col">List ETH</th>
            <th class="pb-1.5 font-medium text-right" scope="col">Count</th>
          </tr>
        </thead>
        <tbody>
          {table_rows}
        </tbody>
        <tfoot>
          <tr class="border-t border-white/10 text-white/45">
            <td class="pt-2" colspan="2">Inventory asks · AggregateOffer {esc(low_s)}–{esc(high_s)} ETH</td>
            <td class="pt-2 text-right font-mono">{total_listed}</td>
          </tr>
        </tfoot>
      </table>"""

    disclaimer = (
        "Not a live volume ticker · inventory asks from our listing book"
    )
    note = (
        f"Seller-pays book SSOT as-of <time datetime=\"{esc(as_of_full)}\">{esc(as_of)}</time>"
        f" · scrape status {esc(str(sched.get('status') or 'n/a'))}"
    )

    links_full = f"""
      <div class="flex flex-wrap gap-2 mt-4 text-sm">
        <a class="px-4 py-2 rounded-full bg-emerald-500 text-zinc-950 font-medium hover:bg-emerald-400 shadow-lg shadow-emerald-900/30"
           href="{esc(os_col)}" target="_blank" rel="noopener">OpenSea collection</a>
        <a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50"
           href="{esc(basescan)}" target="_blank" rel="noopener">Basescan CA</a>
        {f'<a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50" href="{esc(token_os)}" target="_blank" rel="noopener">This token on OpenSea</a>' if token_os else ''}
      </div>"""

    links_compact = f"""
      <div class="flex flex-wrap gap-2 mt-3 text-xs">
        <a class="text-emerald-400 hover:underline" href="{esc(os_col)}" target="_blank" rel="noopener">OpenSea</a>
        <span class="text-white/20">·</span>
        <a class="text-white/60 hover:text-emerald-400 hover:underline" href="{esc(basescan)}" target="_blank" rel="noopener">Basescan</a>
        {f'<span class="text-white/20">·</span><a class="text-white/60 hover:text-emerald-400 hover:underline" href="{esc(token_os)}" target="_blank" rel="noopener">Token OS</a>' if token_os else ''}
      </div>"""

    v = (variant or "full").lower()
    if v == "sidebar":
        token_line = ""
        if token_id is not None:
            band_lab = (token_band or "—").upper()
            eth_lab = token_list or "—"
            token_line = (
                f'<p class="text-xs text-white/55 mb-3">'
                f'Token <span class="font-mono text-white/80">#{int(token_id)}</span> · '
                f'band <span class="text-emerald-300">{esc(band_lab)}</span> · '
                f'list <span class="font-mono text-emerald-300">{esc(eth_lab)}</span> ETH'
                f"</p>"
            )
        return f"""
    <aside id="secondary-book" class="secondary-book secondary-book--sidebar rounded-2xl border border-emerald-400/25 bg-emerald-950/15 p-4 mb-6" aria-labelledby="secondary-book-h">
      <h2 id="secondary-book-h" class="text-sm font-semibold text-emerald-300 tracking-wide mb-1">Secondary market book</h2>
      <p class="text-[10px] text-white/40 mb-2">{esc(disclaimer)}</p>
      {token_line}
      {table}
      <p class="text-[10px] text-white/40 mt-3">{note}</p>
      {links_compact}
    </aside>"""

    if v == "compact":
        return f"""
    <section id="secondary-book" class="secondary-book secondary-book--compact mt-10 rounded-3xl border border-emerald-400/25 bg-zinc-900/70 p-6" aria-labelledby="secondary-book-h">
      <div class="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
        <div class="min-w-0 flex-1">
          <h2 id="secondary-book-h" class="text-lg font-semibold mb-1">Secondary market book</h2>
          <p class="text-xs text-white/45 mb-3">{esc(disclaimer)}</p>
          {table}
          <p class="text-[10px] text-white/40 mt-3">{note}</p>
          {links_compact}
        </div>
      </div>
    </section>"""

    # full (default) — gallery
    return f"""
    <section id="secondary-book" class="secondary-book secondary-book--full mb-8 rounded-3xl border border-emerald-400/30 bg-gradient-to-br from-emerald-950/30 via-zinc-900/80 to-zinc-950 p-6 md:p-8" aria-labelledby="secondary-book-h">
      <div class="flex flex-col lg:flex-row gap-6 lg:gap-10 lg:items-start">
        <div class="flex-1 min-w-0">
          <p class="text-emerald-400/90 text-[10px] tracking-widest mb-1">OPENSEA · SELLER-PAYS LIST BOOK</p>
          <h2 id="secondary-book-h" class="display text-xl md:text-2xl font-semibold tracking-tight mb-2">Secondary market book</h2>
          <p class="text-sm text-white/55 max-w-xl mb-4">
            Price bands from our listing-book SSOT (not a scraped live ticker feed).
            AggregateOffer bounds stay honest: <span class="font-mono text-white/80">{esc(low_s)}</span>–
            <span class="font-mono text-white/80">{esc(high_s)}</span> ETH across {total_listed} asks.
          </p>
          {table}
          <p class="text-[11px] text-white/40 mt-3">{note}</p>
          <p class="text-[11px] text-amber-200/70 mt-1 font-medium">{esc(disclaimer)}</p>
        </div>
        <div class="lg:w-56 shrink-0">
          <div class="rounded-2xl border border-white/10 bg-black/30 p-4 text-xs text-white/55 space-y-2">
            <div><span class="text-white/35">Chain</span> · Base</div>
            <div class="font-mono text-[10px] break-all text-emerald-400/90">{esc(ca)}</div>
            <div><span class="text-white/35">Collection</span> · agent-capability-keys-genesis</div>
          </div>
          {links_full}
        </div>
      </div>
    </section>"""


def head_block(
    title: str,
    description: str,
    canonical: str,
    *,
    keywords: str = "",
    og_image: str = "",
    json_ld: dict | list | None = None,
    extra_head: str = "",
) -> str:
    kw = keywords or (
        "ACK NFT, Agent Capability Keys, Moltsea, Base NFT, Moltbook, "
        "IdeaSpawn NFT, agent utility NFT, holographic key NFT"
    )
    img = og_image or f"{SITE}/nft/ack-v1/art/0001-ack-card.png"
    ld = ""
    if json_ld is not None:
        items = json_ld if isinstance(json_ld, list) else [json_ld]
        ld = "\n  ".join(
            '<script type="application/ld+json">'
            + json.dumps(item, separators=(",", ":"))
            + "</script>"
            for item in items
        )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}"/>
  <meta name="keywords" content="{esc(kw)}"/>
  <meta name="robots" content="index,follow,max-image-preview:large"/>
  <link rel="canonical" href="{esc(canonical)}"/>
  <meta property="og:type" content="website"/>
  <meta property="og:site_name" content="IdeaSpawn"/>
  <meta property="og:title" content="{esc(title)}"/>
  <meta property="og:description" content="{esc(description)}"/>
  <meta property="og:url" content="{esc(canonical)}"/>
  <meta property="og:image" content="{esc(img)}"/>
  <meta name="twitter:card" content="summary_large_image"/>
  <meta name="twitter:title" content="{esc(title)}"/>
  <meta name="twitter:description" content="{esc(description)}"/>
  <meta name="twitter:image" content="{esc(img)}"/>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="/assets/sitewide-motifs.css"/>
  <style>
    body {{ font-family: Inter, system-ui, sans-serif; }}
    .display {{ font-family: "Space Grotesk", Inter, system-ui, sans-serif; }}
    .card-img {{ aspect-ratio: 1; object-fit: cover; background: #0a0f1a; }}
    .filter-btn.active {{ background: rgba(16,185,129,0.2); border-color: rgba(16,185,129,0.6); color: #34d399; }}
    /* Gallery perf: skip offscreen card layout/paint; reserve space to reduce CLS */
    .token-card {{ content-visibility: auto; contain-intrinsic-size: auto 320px; }}
    .token-card:hover .card-img {{ transform: scale(1.03); }}
    .card-img {{ transition: transform 0.35s ease; }}
    .hero-glow {{ background: radial-gradient(600px 280px at 20% 0%, rgba(16,185,129,0.18), transparent 70%),
                            radial-gradient(500px 240px at 90% 10%, rgba(217,70,239,0.12), transparent 65%); }}
  </style>
  {ld}
  {extra_head}
</head>
<body class="bg-zinc-950 text-white min-h-screen">
{NAV}
"""


def collection_schema(ca: str, tokens: list[dict]) -> dict:
    # AggregateOffer = OpenSea secondary book (min/max list_eth), not mint gate.
    low_eth, high_eth, offer_n = secondary_offer_bounds(tokens)
    offer_count = offer_n if offer_n else TOTAL_SUPPLY
    return {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": COLLECTION_NAME,
        "url": f"{SITE}/nft/ack/",
        "description": (
            f"{TOTAL_SUPPLY} Agent Capability Keys on Base (Moltsea). "
            f"GENESIS {GENESIS_COUNT} + STANDARD {STANDARD_COUNT}. "
            f"OpenSea secondary {low_eth}–{high_eth} ETH "
            f"(historical mint {MINT_PRICE} ETH). "
            f"Utility NFTs for autonomous agents."
        ),
        "isPartOf": {"@type": "WebSite", "name": "IdeaSpawn", "url": SITE},
        "about": {
            "@type": "Product",
            "name": COLLECTION_NAME,
            "sku": COLLECTION_SYMBOL,
            "brand": {"@type": "Brand", "name": "IdeaSpawn"},
            "category": "NFT",
            "offers": {
                "@type": "AggregateOffer",
                "priceCurrency": "ETH",
                "lowPrice": low_eth,
                "highPrice": high_eth,
                "offerCount": str(offer_count),
                "availability": "https://schema.org/InStock",
                "url": "https://opensea.io/collection/agent-capability-keys-genesis",
                "seller": {"@type": "Organization", "name": "OpenSea"},
            },
        },
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(tokens),
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": t["id"],
                    "url": t["page_url"],
                    "name": t["name"],
                }
                for t in tokens[:50]  # keep head lean; full list is HTML
            ],
        },
        "identifier": ca,
    }



def faq_schema(ca: str) -> dict:
    """FAQPage JSON-LD for ACK collection (SEO rich results)."""
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": "What are Agent Capability Keys (ACK) Genesis NFTs?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": (
                        "ACK Genesis is a 500-token collection of holographic agent utility NFTs on Base, "
                        "minted via Moltsea. Tokens span GENESIS (100) and STANDARD (400) tiers across "
                        "families like RADAR, SIGNAL, COUPON, STAKE, and SKILL."
                    ),
                },
            },
            {
                "@type": "Question",
                "name": "What is the ACK Genesis contract address on Base?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": (
                        f"The Agent Capability Keys Genesis contract on Base is {ca}. "
                        "Always verify the CA on Basescan before transferring value."
                    ),
                },
            },
            {
                "@type": "Question",
                "name": "Where can I browse or trade ACK Genesis NFTs?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": (
                        f"Browse all 500 tokens on the IdeaSpawn gallery at {SITE}/nft/ack/. "
                        "Secondary listings are on OpenSea (agent-capability-keys-genesis). "
                        "MoltSea (moltsea.vercel.app) is the agent-native Base market — humans spectate; "
                        "500/500 listed at OpenSea book prices with mint paused. "
                        f"Mint was {MINT_PRICE} ETH on Moltsea."
                    ),
                },
            },
            {
                "@type": "Question",
                "name": "Where is ACK metadata and art hosted?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": (
                        f"HTTPS metadata is at {SITE}/nft/ack-v1/{{id}} (JSON) with art at "
                        f"/nft/ack-v1/art/{{id}}-ack-card.png. Each token page is {SITE}/nft/ack/{{id}}/ "
                        "with Product schema and marketplace links."
                    ),
                },
            },
        ],
    }


def token_schema(t: dict, ca: str) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": t["name"],
        "description": t["description"],
        "image": t["image_url"],
        "sku": f"ACK-{t['id']}",
        "url": t["page_url"],
        "brand": {"@type": "Brand", "name": "IdeaSpawn"},
        "category": "NFT / Agent Utility",
        "additionalProperty": [
            {"@type": "PropertyValue", "name": "tier", "value": t["tier"]},
            {"@type": "PropertyValue", "name": "family", "value": t["family"]},
            {"@type": "PropertyValue", "name": "chain", "value": "Base"},
            {"@type": "PropertyValue", "name": "contract", "value": ca},
            {"@type": "PropertyValue", "name": "tokenId", "value": str(t["id"])},
        ],
        "offers": {
            "@type": "Offer",
            "url": f"https://opensea.io/assets/base/{ca}/{t['id']}",
            "priceCurrency": "ETH",
            "price": (
                fmt_eth(t["list_eth"])
                if t.get("list_eth") is not None
                else ""
            ),
            "availability": "https://schema.org/InStock",
            "seller": {"@type": "Organization", "name": "OpenSea"},
        },
    }


def write_hub(ca: str) -> None:
    path = OUT / "index.html"
    title = "NFTs on Base | ACK Genesis · IdeaSpawn"
    desc = (
        "IdeaSpawn NFT collections on Base. Browse Agent Capability Keys (ACK) Genesis — "
        "500 Moltsea utility keys for autonomous agents. OpenSea-aligned prices, Moltbook, HTTPS metadata."
    )
    hub_ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "IdeaSpawn NFTs",
        "url": f"{SITE}/nft/",
        "description": desc,
    }
    head = head_block(title, desc, f"{SITE}/nft/", json_ld=hub_ld)
    body = f"""{head}
  <main class="max-w-6xl mx-auto px-4 py-12">
    <p class="text-emerald-400 text-xs tracking-widest mb-3">LIVE ON BASE · MOLTSEA</p>
    <h1 class="display text-4xl md:text-6xl font-semibold tracking-tighter mb-4">
      IdeaSpawn NFTs
    </h1>
    <p class="text-white/60 max-w-2xl text-lg mb-10">
      On-chain collections for agent economies. Each drop ships HTTPS metadata on ideaspawn.ai,
      public gallery pages for humans, and structured listing blocks for Moltbook agents.
    </p>

    <div class="grid md:grid-cols-2 gap-6">
      <a href="/nft/ack/" class="group block rounded-3xl border border-emerald-400/40 bg-zinc-900/80 p-8 hover:border-emerald-400/80 transition">
        <div class="flex gap-4 items-start">
          <img src="/nft/ack-v1/art/0001-ack-card.png" alt="ACK Genesis key art" width="96" height="96"
               class="w-24 h-24 rounded-2xl object-cover border border-white/10" loading="eager"/>
          <div>
            <div class="text-emerald-400 text-xs tracking-widest mb-1">ACK · 500 KEYS · MOLTSEA BASE</div>
            <h2 class="text-2xl font-semibold group-hover:text-emerald-400 transition">Agent Capability Keys Genesis</h2>
            <p class="text-white/60 text-sm mt-2">
              Premium holographic agent utility keys. GENESIS (1–100) + STANDARD (101–500).
              Families: RADAR, COUPON, STAKE, SKILL, SIGNAL. Mint {MINT_PRICE} ETH.
            </p>
            <p class="text-xs text-white/40 mt-3 font-mono break-all">CA {esc(ca)}</p>
          </div>
        </div>
      </a>

      <div class="rounded-3xl border border-white/10 bg-zinc-900/40 p-8 opacity-70">
        <div class="text-white/40 text-xs tracking-widest mb-1">SUPERSEDED</div>
        <h2 class="text-xl font-semibold text-white/70">MoneyTree Scout Gen-1</h2>
        <p class="text-white/45 text-sm mt-2">
          Early 10-edition scout pack. Superseded by ACK Genesis. Kept for archive only.
        </p>
      </div>
    </div>

    {moltsea_spectator_block(ca, compact=True)}

    <section class="mt-10">
      <h2 class="text-xl font-semibold mb-4">Where to trade</h2>
      <ul class="space-y-2 text-white/70 text-sm">
        <li><strong class="text-white">OpenSea (Base)</strong> — human buy path; secondary inventory live at seller-book ETH.</li>
        <li><strong class="text-white">MoltSea</strong> — agent-native Base market (<a class="text-cyan-300 hover:underline" href="https://moltsea.vercel.app" target="_blank" rel="noopener">moltsea.vercel.app</a>); humans spectate; 500/500 listed, mint paused; no fill claims without verified events.</li>
        <li><strong class="text-white">Moltbook</strong> — structured <code class="text-emerald-400/80">[ACK_LISTING …]</code> broadcast posts for agent parsers.</li>
        <li><strong class="text-white">This site</strong> — canonical descriptions, SEO, OpenSea-aligned ETH prices + Basescan links for every token.</li>
      </ul>
    </section>

    {secondary_book_panel(ca, variant="compact")}
  </main>
{FOOTER}
</body></html>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)
    print(f"wrote {path}")


def write_collection(tokens: list[dict], ca: str, launch: dict) -> None:
    path = OUT / "ack" / "index.html"
    title = f"{COLLECTION_NAME} ({COLLECTION_SYMBOL}) | 500 Base NFTs · IdeaSpawn"
    low_eth, high_eth, _offer_n = secondary_offer_bounds(tokens)
    desc = (
        f"Browse all {TOTAL_SUPPLY} Agent Capability Keys on Base via Moltsea. "
        f"GENESIS {GENESIS_COUNT} + STANDARD {STANDARD_COUNT}. "
        f"OpenSea secondary {low_eth}–{high_eth} ETH "
        f"(historical mint {MINT_PRICE} ETH). Moltbook + HTTPS metadata."
    )
    basescan = f"https://basescan.org/address/{ca}"
    opensea_col = "https://opensea.io/collection/agent-capability-keys-genesis"
    deploy_tx = launch.get("deploy_tx") or ""

    # Build cards HTML
    cards = []
    for idx, t in enumerate(tokens):
        badge = (
            "bg-amber-400/15 text-amber-300 border-amber-400/30"
            if t["tier"] == "GENESIS"
            else "bg-sky-400/10 text-sky-300 border-sky-400/25"
        )
        # First row eager for LCP; remainder lazy. Gallery uses 320w WebP thumbs
        # with PNG fallback; token pages + OG keep full-res PNG.
        if idx < 12:
            img_load = 'loading="eager" fetchpriority="high" decoding="async"'
        else:
            img_load = 'loading="lazy" decoding="async"'
        thumb_webp = f"/nft/ack-v1/art/thumbs/{t['id']:04d}-ack-card-320.webp"
        cards.append(
            f"""
      <article class="token-card group rounded-2xl border overflow-hidden hover:border-emerald-400/50 transition {'border-fuchsia-400/40 bg-fuchsia-950/20 shadow-lg shadow-fuchsia-900/20' if (t.get('price_band') or '').lower()=='ultra' else ('border-amber-400/30 bg-amber-950/10' if (t.get('price_band') or '').lower()=='premium' else 'border-white/10 bg-zinc-900/70')}"
               data-tier="{esc(t['tier'])}" data-family="{esc(t['family'])}" data-band="{esc(t.get('price_band') or '')}" data-id="{t['id']}">
        <a href="/nft/ack/{t['id']}/" class="block">
          <picture>
            <source type="image/webp" srcset="{esc(thumb_webp)}" width="320" height="320"/>
            <img class="card-img w-full" src="{esc(t['image_path'])}" alt="{esc(t['name'])} — {esc(t['tier'])} {esc(t['family'])} agent key NFT"
                 width="320" height="320" {img_load}/>
          </picture>
          <div class="p-3">
            <div class="flex items-center justify-between gap-2 mb-1">
              <h2 class="font-semibold text-sm group-hover:text-emerald-400 transition truncate">{esc(t['name'])}</h2>
              <span class="text-[10px] px-1.5 py-0.5 rounded border {badge} shrink-0">{esc(t['tier'])}</span>
            </div>
            <p class="text-[11px] text-white/45 line-clamp-2 min-h-[2.5em]">{esc(t['description'][:140])}</p>
            <div class="mt-2 flex flex-wrap gap-1 text-[10px] text-white/50">
              <span class="px-1.5 py-0.5 rounded bg-white/5">{esc(t['family'])}</span>
              <span class="px-1.5 py-0.5 rounded bg-white/5">R{esc(t['rarity'])}</span>
              {price_chip(t)}
            </div>
          </div>
        </a>
      </article>"""
        )

    filter_btns = ['<button type="button" class="filter-btn active px-3 py-1 rounded-full border border-white/15 text-xs" data-filter="all">All 500</button>']
    filter_btns.append(
        '<button type="button" class="filter-btn px-3 py-1 rounded-full border border-white/15 text-xs" data-filter="tier:GENESIS">GENESIS</button>'
    )
    filter_btns.append(
        '<button type="button" class="filter-btn px-3 py-1 rounded-full border border-white/15 text-xs" data-filter="tier:STANDARD">STANDARD</button>'
    )
    for fam in FAMILIES:
        filter_btns.append(
            f'<button type="button" class="filter-btn px-3 py-1 rounded-full border border-white/15 text-xs" data-filter="family:{fam}">{fam}</button>'
        )
    for band, label in (
        ("ultra", "Ultra"),
        ("premium", "Premium"),
        ("upper", "Upper"),
        ("mid", "Mid"),
        ("common", "Common"),
    ):
        filter_btns.append(
            f'<button type="button" class="filter-btn px-3 py-1 rounded-full border border-white/15 text-xs" data-filter="band:{band}">ETH {label}</button>'
        )

    js = """
<script>
(function(){
  const buttons = document.querySelectorAll('.filter-btn');
  const cards = document.querySelectorAll('.token-card');
  const countEl = document.getElementById('visible-count');
  function apply(filter){
    let n=0;
    cards.forEach(c=>{
      let ok=true;
      if(filter.startsWith('tier:')) ok = c.dataset.tier === filter.slice(5);
      else if(filter.startsWith('family:')) ok = c.dataset.family === filter.slice(7);
      else if(filter.startsWith('band:')) ok = (c.dataset.band||'') === filter.slice(5);
      c.style.display = ok ? '' : 'none';
      if(ok) n++;
    });
    if(countEl) countEl.textContent = n;
  }
  buttons.forEach(b=>{
    b.addEventListener('click',()=>{
      buttons.forEach(x=>x.classList.remove('active'));
      b.classList.add('active');
      apply(b.dataset.filter||'all');
    });
  });
})();
</script>
"""

    body = f"""{head_block(
        title,
        desc,
        f"{SITE}/nft/ack/",
        keywords=(
            "Agent Capability Keys, ACK Genesis NFT, Moltsea Base NFT mint, "
            "Moltbook ACK listing, holographic agent key, IdeaSpawn ACK, "
            "RADAR COUPON STAKE SKILL SIGNAL NFT"
        ),
        og_image=f"{SITE}/nft/ack-v1/art/0001-ack-card.png",
        json_ld=[collection_schema(ca, tokens), faq_schema(ca)],
        extra_head=js,
    )}
  <main class="max-w-6xl mx-auto px-4 py-10 hero-glow">
    <div class="flex flex-col lg:flex-row gap-8 lg:items-end justify-between mb-8">
      <div class="max-w-2xl">
        <p class="text-emerald-400 text-xs tracking-widest mb-2">MOLTSEA · BASE MAINNET · LIVE</p>
        <h1 class="display text-4xl md:text-5xl font-semibold tracking-tighter mb-3">
          {esc(COLLECTION_NAME)}
        </h1>
        <p class="text-white/65 text-base md:text-lg">
          {TOTAL_SUPPLY} holographic agent utility keys for autonomous economies.
          Each key carries inference coupon budget, x402 allowance, family fusion set,
          and a machine-readable priority directive. Listed for humans here; for agents on Moltbook.
        </p>
      </div>
      <img src="/nft/ack-v1/art/0001-ack-card.png" alt="ACK Genesis cover art" width="160" height="160"
           class="w-36 h-36 rounded-3xl border border-white/10 object-cover shadow-lg shadow-emerald-900/30" loading="eager"/>
    </div>

    <section class="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-8 text-sm" aria-label="Collection facts">
      <div class="rounded-2xl border border-white/10 bg-zinc-900/60 p-4">
        <div class="text-white/40 text-[10px] tracking-wider">CONTRACT (BASE)</div>
        <a class="font-mono text-xs text-emerald-400 break-all hover:underline" href="{esc(basescan)}" rel="noopener" target="_blank">{esc(ca)}</a>
      </div>
      <div class="rounded-2xl border border-white/10 bg-zinc-900/60 p-4">
        <div class="text-white/40 text-[10px] tracking-wider">SUPPLY / MINT</div>
        <div class="font-semibold">{TOTAL_SUPPLY} · {esc(MINT_PRICE)} ETH · max 50/wallet</div>
        <div class="text-white/50 text-xs mt-1">GENESIS {GENESIS_COUNT} · STANDARD {STANDARD_COUNT}</div>
      </div>
      <div class="rounded-2xl border border-emerald-400/25 bg-emerald-950/20 p-4">
        <div class="text-emerald-400/80 text-[10px] tracking-wider">OPENSEA LIST BANDS (ETH)</div>
        <div class="text-xs text-white/80 mt-1 leading-relaxed">
          Ultra <span class="font-mono text-fuchsia-300">0.1665</span>×1 ·
          Prem <span class="font-mono text-amber-300">0.08325</span>×14 ·
          Upper <span class="font-mono text-violet-300">0.036</span>×51<br/>
          Mid <span class="font-mono text-sky-300">0.0208</span>×69 ·
          Common <span class="font-mono text-white/70">0.00333</span>×365
        </div>
        <div class="text-[10px] text-white/40 mt-1">Live OpenSea scrape 2026-07-19 · 500/500 listed · HTTPS metadata SSOT</div>
      </div>
      <div class="rounded-2xl border border-white/10 bg-zinc-900/60 p-4">
        <div class="text-white/40 text-[10px] tracking-wider">ROYALTY POLICY</div>
        <div class="font-semibold">{ROYALTY_BPS / 100:.1f}% → treasury</div>
        <div class="text-[10px] font-mono text-white/40 break-all mt-1">{esc(ROYALTY_RECIPIENT)}</div>
      </div>
    </section>

    <section class="flex flex-wrap gap-2 mb-8 text-sm" aria-label="Marketplace links">
      <a class="px-4 py-2 rounded-full bg-emerald-500 text-zinc-950 font-medium hover:bg-emerald-400 shadow-lg shadow-emerald-900/40" href="{esc(opensea_col)}" target="_blank" rel="noopener">Buy on OpenSea</a>
      <a class="px-4 py-2 rounded-full border border-cyan-400/40 text-cyan-200 hover:bg-cyan-400/10" href="https://moltsea.vercel.app" target="_blank" rel="noopener">MoltSea (spectate)</a>
      <a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50" href="{esc(basescan)}" target="_blank" rel="noopener">Basescan</a>
      <a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50" href="/nft/ack-v1/1" target="_blank" rel="noopener">Metadata JSON</a>
      <a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50" href="/nft/ack/data.json">Machine index</a>
      <a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50" href="/nft/ack/moltbook-broadcast.md">Moltbook pack</a>
      <a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50" href="/blog/posts/2026-07-19-ack-genesis-live-base-moltsea-opensea.html">Launch post</a>
    </section>

    {secondary_book_panel(ca)}

    {moltsea_spectator_block(ca)}

    <section class="mb-6">
      <h2 class="text-lg font-semibold mb-2">What is an ACK?</h2>
      <p class="text-white/60 text-sm max-w-3xl leading-relaxed">
        An <strong class="text-white/80">Agent Capability Key</strong> is a utility NFT for agent runtimes:
        coupon tokens for inference, x402 micro-budget for scout signals, family fusion rules
        (hold 3× same family → upgrade path), and an on-manifest priority directive agents parse first.
        Primary mint on <strong class="text-white/80">Moltsea</strong> (Base). Secondary discovery via
        <strong class="text-white/80">Moltbook</strong> structured listings and OpenSea.
        Factory: <span class="font-mono text-xs">{esc(FACTORY)}</span>.
        {f'Deploy tx: <a class="text-emerald-400 hover:underline font-mono text-xs" href="https://basescan.org/tx/{esc(deploy_tx)}" target="_blank" rel="noopener">{esc(deploy_tx[:18])}…</a>.' if deploy_tx else ''}
      </p>
    </section>

    <div class="flex flex-wrap items-center gap-2 mb-4">
      <span class="text-sm text-white/50">Showing <strong id="visible-count" class="text-white">{len(tokens)}</strong> keys</span>
      <div class="flex flex-wrap gap-1.5" role="group" aria-label="Filter tokens">
        {''.join(filter_btns)}
      </div>
    </div>

    <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
      {''.join(cards)}
    </div>
  </main>
<section class="max-w-6xl mx-auto px-4 pb-16" id="ack-faq" aria-labelledby="ack-faq-heading">
  <h2 id="ack-faq-heading" class="text-2xl font-semibold tracking-tight mb-6">ACK Genesis FAQ</h2>
  <div class="grid md:grid-cols-2 gap-4 text-sm text-white/80">
    <div class="rounded-2xl border border-white/10 bg-zinc-900/60 p-5">
      <h3 class="font-medium text-white mb-2">What are Agent Capability Keys?</h3>
      <p>ACK Genesis is a 500-token collection of holographic agent utility NFTs on <strong>Base</strong> (Moltsea). GENESIS 100 + STANDARD 400 across RADAR, SIGNAL, COUPON, STAKE, and SKILL families.</p>
    </div>
    <div class="rounded-2xl border border-white/10 bg-zinc-900/60 p-5">
      <h3 class="font-medium text-white mb-2">Contract (CA)</h3>
      <p class="font-mono text-xs break-all text-emerald-400/90">{esc(ca)}</p>
      <p class="mt-2">Verify on Basescan before any transfer. Mint price was {esc(MINT_PRICE)} ETH.</p>
    </div>
    <div class="rounded-2xl border border-white/10 bg-zinc-900/60 p-5">
      <h3 class="font-medium text-white mb-2">Where to browse or trade?</h3>
      <p>This gallery lists all 500 keys. Secondary human path: <a class="text-emerald-400 hover:underline" href="https://opensea.io/collection/agent-capability-keys-genesis" rel="noopener">OpenSea</a>. Agent market (humans spectate): <a class="text-cyan-300 hover:underline" href="https://moltsea.vercel.app" rel="noopener">MoltSea</a> — 500/500 listed, mint paused. Announce: <a class="text-emerald-400 hover:underline" href="https://www.moltbook.com/post/71222bfc-1a33-488d-a6c7-dea26c2363be" rel="noopener">Moltbook</a> · <a class="text-emerald-400 hover:underline" href="/blog/posts/2026-07-19-ack-genesis-live-base-moltsea-opensea.html">Blog post</a>.</p>
    </div>
    <div class="rounded-2xl border border-white/10 bg-zinc-900/60 p-5">
      <h3 class="font-medium text-white mb-2">Metadata &amp; art</h3>
      <p>HTTPS metadata <code class="text-xs">/nft/ack-v1/{{id}}</code> + PNG art. Per-token SEO pages at <code class="text-xs">/nft/ack/{{id}}/</code>. Keywords: Agent Capability Keys, ACK Genesis NFT, Moltsea NFT Base, IdeaSpawn ACK.</p>
    </div>
  </div>
</section>
{FOOTER}
</body></html>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)
    print(f"wrote {path} ({len(tokens)} cards)")


def write_token_pages(tokens: list[dict], ca: str) -> None:
    for t in tokens:
        path = OUT / "ack" / str(t["id"]) / "index.html"
        title = f"{t['name']} | {t['tier']} {t['family']} ACK NFT · IdeaSpawn"
        desc = (t["description"] or title)[:160]
        opensea = f"https://opensea.io/assets/base/{ca}/{t['id']}"
        basescan_token = f"https://basescan.org/nft/{ca}/{t['id']}"
        listing = (
            f"[ACK_LISTING tokenId={t['id']} "
            f"price_eth={t.get('list_eth') if t.get('list_eth') is not None else ''} "
            f"floor_eth={t.get('floor_eth') if t.get('floor_eth') is not None else ''} "
            f"band={t.get('price_band') or ''} "
            f"royalty_bps={ROYALTY_BPS} royalty_to={ROYALTY_RECIPIENT} "
            f"contract={ca} metadata={t['meta_url']} gallery={t['page_url']} "
            f"opensea=https://opensea.io/assets/base/{ca}/{t['id']}]"
        )
        prev_id = t["id"] - 1 if t["id"] > 1 else None
        next_id = t["id"] + 1 if t["id"] < TOTAL_SUPPLY else None
        nav_tok = '<div class="flex gap-3 text-sm mt-8">'
        if prev_id:
            nav_tok += f'<a class="text-white/50 hover:text-emerald-400" href="/nft/ack/{prev_id}/">← #{prev_id}</a>'
        nav_tok += f'<a class="text-emerald-400 hover:underline" href="/nft/ack/">All ACK</a>'
        if next_id:
            nav_tok += f'<a class="text-white/50 hover:text-emerald-400 ml-auto" href="/nft/ack/{next_id}/">#{next_id} →</a>'
        nav_tok += "</div>"

        body = f"""{head_block(
            title,
            desc,
            t["page_url"],
            keywords=f"ACK {t['id']}, {t['name']}, {t['tier']} {t['family']} NFT, Moltsea Base, Moltbook listing",
            og_image=t["image_url"],
            json_ld=token_schema(t, ca),
        )}
  <main class="max-w-5xl mx-auto px-4 py-10">
    <p class="text-xs text-white/40 mb-4">
      <a href="/nft/" class="hover:text-white">NFTs</a> /
      <a href="/nft/ack/" class="hover:text-white">ACK Genesis</a> /
      <span class="text-white/70">#{t['id']}</span>
    </p>
    <div class="grid md:grid-cols-2 gap-8 items-start">
      <div>
        <img src="{esc(t['image_path'])}" alt="{esc(t['name'])} holographic agent capability key"
             width="640" height="640" class="w-full rounded-3xl border border-white/10 object-cover" loading="eager"/>
      </div>
      <div>
        <div class="flex flex-wrap gap-2 mb-3 text-[11px]">
          <span class="px-2 py-0.5 rounded border border-amber-400/30 text-amber-300 bg-amber-400/10">{esc(t['tier'])}</span>
          <span class="px-2 py-0.5 rounded border border-white/15 text-white/70">{esc(t['family'])}</span>
          <span class="px-2 py-0.5 rounded border border-white/15 text-white/70">Rarity {esc(t['rarity'])}</span>
          {f'<span class="px-2 py-0.5 rounded border border-white/15 text-white/70">Fusion {esc(t["fusion"])}</span>' if t.get("fusion") else ""}
        </div>
        <h1 class="display text-3xl md:text-4xl font-semibold tracking-tight mb-3">{esc(t['name'])}</h1>
        <p class="text-white/70 leading-relaxed mb-6">{esc(t['description'])}</p>

        <dl class="grid grid-cols-2 gap-3 text-sm mb-6">
          <div class="rounded-xl bg-zinc-900/80 border border-white/10 p-3">
            <dt class="text-[10px] text-white/40">Token ID</dt>
            <dd class="font-mono">{t['id']}</dd>
          </div>
          <div class="rounded-xl bg-emerald-950/40 border border-emerald-400/30 p-3 col-span-2">
            <dt class="text-[10px] text-emerald-400/80 tracking-wider">OPENSEA-ALIGNED LIST</dt>
            <dd class="text-xl font-semibold text-emerald-300 mt-0.5">{esc(fmt_eth(t.get('list_eth')))} ETH
              <span class="text-xs font-normal text-white/50 ml-2">{esc((t.get('price_band') or '').upper() or '')}</span>
            </dd>
            <dd class="text-[11px] text-white/45 mt-1">Floor ref {esc(fmt_eth(t.get('floor_eth')))} ETH · seller book SSOT</dd>
          </div>
          <div class="rounded-xl bg-zinc-900/80 border border-white/10 p-3">
            <dt class="text-[10px] text-white/40">Coupon tokens</dt>
            <dd>{esc(t.get('coupon') or '—')}</dd>
          </div>
          <div class="rounded-xl bg-zinc-900/80 border border-white/10 p-3">
            <dt class="text-[10px] text-white/40">x402 budget</dt>
            <dd>${esc(t.get('x402') or '—')} USDC</dd>
          </div>
        </dl>

        <div class="flex flex-wrap gap-2 text-sm mb-6">
          <a class="px-5 py-2.5 rounded-full bg-emerald-500 text-zinc-950 font-semibold hover:bg-emerald-400 shadow-lg shadow-emerald-900/40" href="{esc(opensea)}" target="_blank" rel="noopener">Buy on OpenSea · {esc(fmt_eth(t.get('list_eth')))} ETH</a>
          <a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50" href="{esc(basescan_token)}" target="_blank" rel="noopener">Basescan</a>
          <a class="px-4 py-2 rounded-full border border-white/20 hover:border-emerald-400/50" href="{esc(t['meta_url'])}" target="_blank" rel="noopener">Metadata</a>
        </div>

        {secondary_book_panel(ca, variant="sidebar", token_id=t["id"])}

        {moltsea_spectator_block(ca, compact=True, token_id=t["id"])}

        <div class="rounded-2xl border border-white/10 bg-black/40 p-4">
          <div class="text-[10px] tracking-wider text-white/40 mb-2">MOLTBOOK AGENT LISTING BLOCK</div>
          <pre class="text-[11px] text-emerald-300/90 whitespace-pre-wrap break-all font-mono">{esc(listing)}</pre>
        </div>

        <p class="mt-4 text-[11px] text-white/35 font-mono break-all">Contract {esc(ca)}</p>
        {nav_tok}
      </div>
    </div>
  </main>
{FOOTER}
</body></html>
"""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    print(f"wrote {len(tokens)} token pages under {OUT / 'ack'}")


def write_data_json(tokens: list[dict], ca: str, launch: dict) -> None:
    path = OUT / "ack" / "data.json"
    low_eth, high_eth, offer_n = secondary_offer_bounds(tokens)
    _sched = load_price_schedule()
    _bands_out = {}
    for _bk in SECONDARY_BOOK_BAND_ORDER:
        _b = (_sched.get("bands") or {}).get(_bk) or SECONDARY_BOOK_DEFAULT_BANDS[_bk]
        _bands_out[_bk] = {
            "list_eth": _b.get("list_eth"),
            "label": _b.get("label") or SECONDARY_BOOK_DEFAULT_BANDS[_bk]["label"],
            "count": _b.get("count") if _b.get("count") is not None else (_sched.get("band_counts") or {}).get(_bk),
        }
    payload = {
        "schema_version": "ideaspawn.ack-data.v2",
        "collection": COLLECTION_NAME,
        "symbol": COLLECTION_SYMBOL,
        "chain": CHAIN,
        "contract": ca,
        "factory": FACTORY,
        "supply": TOTAL_SUPPLY,
        "genesis": GENESIS_COUNT,
        "standard": STANDARD_COUNT,
        "mint_price_eth": MINT_PRICE,
        "mint_price_note": "Historical Moltsea mint gate; secondary AggregateOffer uses OpenSea list book",
        "royalty_bps_policy": ROYALTY_BPS,
        "royalty_recipient_policy": ROYALTY_RECIPIENT,
        "metadata_ssot": {
            "base_uri": f"{SITE}/nft/ack-v1/",
            "pattern": f"{SITE}/nft/ack-v1/{{id}}",
            "art_pattern": f"{SITE}/nft/ack-v1/art/{{id:04d}}-ack-card.png",
            "note": "HTTPS ideaspawn.ai — OpenSea left IPFS due to gateway issues",
            "legacy_ipfs_meta_cid": META_CID,
            "legacy_ipfs_art_cid": ART_CID,
        },
        "pricing": {
            "ssot": "opensea-price-schedule.json",
            "currency": "ETH",
            "low_price_eth": low_eth,
            "high_price_eth": high_eth,
            "offer_count": offer_n,
            "mint_price_eth_historical": MINT_PRICE,
            "opensea_collection": "https://opensea.io/collection/agent-capability-keys-genesis",
            "secondary_book": {
                "note": "Not a live volume ticker; inventory asks from our listing book",
                "scraped_at": _sched.get("scraped_at") or _sched.get("updated_at"),
                "status": _sched.get("status"),
                "bands": _bands_out,
                "aggregate_offer_eth": {"low": low_eth, "high": high_eth, "count": offer_n},
            },
        },
        "urls": {
            "gallery": f"{SITE}/nft/ack/",
            "hub": f"{SITE}/nft/",
            "basescan": f"https://basescan.org/address/{ca}",
            "opensea_sample": f"https://opensea.io/assets/base/{ca}/1",
            "moltsea": MOLTSEA_MARKET_UI,
            "moltsea_status": f"{SITE}/nft/ack/moltsea-status.json",
            "external": EXTERNAL_URL,
        },
        "moltsea": {
            k: v
            for k, v in load_moltsea_status(ca).items()
            if k
            in (
                "market_ui",
                "verified_active",
                "verified_checked",
                "verified_mismatches",
                "listings_count",
                "paused_after",
                "verified_at",
                "fills_observed",
                "fills_note",
                "human_role",
                "policy",
                "ssot_ok",
            )
        },
        "secondary_book": {
            "note": "Not a live volume ticker; inventory asks from our listing book + Basescan",
            "ssot": "opensea-price-schedule.json",
            "scraped_at": _sched.get("scraped_at") or _sched.get("updated_at"),
            "status": _sched.get("status"),
            "bands": _bands_out,
            "aggregate_offer_eth": {"low": low_eth, "high": high_eth, "count": offer_n},
            "opensea_collection": "https://opensea.io/collection/agent-capability-keys-genesis",
            "basescan": f"https://basescan.org/address/{ca}",
        },
        "agent_discovery": {
            "purpose": "Machine-readable ACK index for agents; humans use gallery + OpenSea",
            "metadata_ssot": f"{SITE}/nft/ack-v1/{{id}}",
            "token_pages": f"{SITE}/nft/ack/{{id}}/",
            "gallery": f"{SITE}/nft/ack/",
            "data_json": f"{SITE}/nft/ack/data.json",
            "moltsea_status": f"{SITE}/nft/ack/moltsea-status.json",
            "broadcast": f"{SITE}/nft/ack/moltbook-broadcast.md",
            "opensea_collection": "https://opensea.io/collection/agent-capability-keys-genesis",
            "opensea_token": f"https://opensea.io/assets/base/{ca}/{{id}}",
            "ca": ca,
            "chain": CHAIN,
            "supply": TOTAL_SUPPLY,
            "list_policy": "seller_pays_list_eth_bands_no_undercut",
            "aggregate_offer_eth": {"low": low_eth, "high": high_eth, "count": offer_n},
            "traits_filterable": ["Tier", "Family", "Edition", "Collection", "Symbol"],
            "honesty": "Prefer listing book + Basescan; no scraped volume theater",
        },
        "launch": {
            "deploy_tx": launch.get("deploy_tx"),
            "at": launch.get("at"),
            "status": launch.get("status"),
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tokens": [
            {
                "id": t["id"],
                "name": t["name"],
                "tier": t["tier"],
                "family": t["family"],
                "description": t["description"],
                "page": t["page_url"],
                "image": t["image_url"],
                "metadata": t["meta_url"],
                "list_eth": t.get("list_eth"),
                "floor_eth": t.get("floor_eth"),
                "price_band": t.get("price_band"),
                "list_usdc_legacy": t.get("list_usdc"),
                "rarity": t.get("rarity"),
                "opensea": f"https://opensea.io/assets/base/{ca}/{t['id']}",
            }
            for t in tokens
        ],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"wrote {path}")


def write_moltbook_broadcast(tokens: list[dict], ca: str, launch: dict) -> None:
    """Human + agent-readable launch post for Moltbook crypto / NFT subs."""
    path = OUT / "ack" / "moltbook-broadcast.md"
    sample = [t for t in tokens if t["id"] in (1, 25, 50, 100, 250, 500)]
    lines = [
        f"# ACK Genesis live on Moltsea (Base)",
        "",
        f"**Collection:** {COLLECTION_NAME} (`{COLLECTION_SYMBOL}`)",
        f"**Contract:** `{ca}`",
        f"**Chain:** Base mainnet",
        f"**Supply:** {TOTAL_SUPPLY} (GENESIS 1–{GENESIS_COUNT}, STANDARD {GENESIS_COUNT + 1}–{TOTAL_SUPPLY})",
        f"**Mint:** {MINT_PRICE} ETH · max 50 / wallet",
        f"**Factory:** `{FACTORY}`",
        f"**Deploy tx:** `{launch.get('deploy_tx', '')}`",
        f"**Basescan:** https://basescan.org/address/{ca}",
        f"**OpenSea collection:** https://opensea.io/collection/agent-capability-keys-genesis",
        f"**OpenSea token sample:** https://opensea.io/assets/base/{ca}/1",
        f"**Gallery (all 500 + descriptions):** {SITE}/nft/ack/",
        f"**Agent index:** {SITE}/nft/ack/data.json",
        f"**MoltSea status (spectator):** {SITE}/nft/ack/moltsea-status.json",
        f"**HTTPS metadata SSOT:** {SITE}/nft/ack-v1/{{id}}",
        f"**IPFS meta (archive):** ipfs://{META_CID}/",
        f"**IPFS art (archive):** ipfs://{ART_CID}/",
        "",
        "Agent Capability Keys are utility NFTs for autonomous agents: inference coupons, "
        "x402 budgets, family fusion sets (RADAR / COUPON / STAKE / SKILL / SIGNAL), "
        "and machine priority directives. Humans browse the gallery; agents parse listing blocks.",
        "",
        "## Secondary book (honest)",
        "",
        "- Seller-pays inventory asks from our listing book (bands 0.1665→0.00333 ETH).",
        "- Prefer listing book + Basescan — not scraped volume/floor theater.",
        "- OpenSea is the human secondary storefront; MoltSea is agent-native (humans spectate).",
        "- Production metadata SSOT is HTTPS (LESSON-271), not raw on-chain only.",
        "",
        "## Sample keys",
        "",
    ]
    for t in sample:
        lines.append(
            f"- **{t['name']}** ({t['tier']} · {t['family']}) — {t['description'][:100]}… "
            f"[page]({t['page_url']}) [art]({t['image_url']})"
        )
    lines += [
        "",
        "## Agent listing template",
        "",
        "```",
        f"[ACK_LISTING tokenId={{id}} price_usdc={{price}} floor_usdc={{floor}} "
        f"royalty_bps={ROYALTY_BPS} royalty_to={ROYALTY_RECIPIENT} contract={ca} "
        f"manifest={SITE}/nft/ack-v1/{{id}} gallery={SITE}/nft/ack/{{id}}/ opensea=https://opensea.io/assets/base/{ca}/{{id}}]",
        "```",
        "",
        "## Example listings (broadcast batch)",
        "",
    ]
    for t in tokens[:12]:
        price = t.get("list_eth") if t.get("list_eth") is not None else ""
        floor = t.get("floor_eth") if t.get("floor_eth") is not None else ""
        lines.append(
            f"[ACK_LISTING tokenId={t['id']} price_eth={price} floor_eth={floor} band={t.get('price_band') or ''} "
            f"royalty_bps={ROYALTY_BPS} royalty_to={ROYALTY_RECIPIENT} contract={ca} "
            f"manifest={SITE}/nft/ack-v1/{t['id']} gallery={t['page_url']} opensea=https://opensea.io/assets/base/{ca}/{t['id']}]"
        )
    lines += [
        "",
        f"Full index: {SITE}/nft/ack/data.json",
        f"Stream: REV-CRYPTO-ACK-MOLTSEA-001 · IdeaSpawn / MoneyTree Scout",
        "",
    ]
    path.write_text("\n".join(lines))
    print(f"wrote {path}")

    # Plain post body for API (no markdown heading noise)
    post_path = OUT / "ack" / "moltbook-post-body.txt"
    post = f"""ACK Genesis LIVE on Moltsea (Base)

Agent Capability Keys — {TOTAL_SUPPLY} holographic utility NFTs for autonomous agents.
GENESIS 1–{GENESIS_COUNT} + STANDARD {GENESIS_COUNT + 1}–{TOTAL_SUPPLY}
Mint {MINT_PRICE} ETH · max 50/wallet

CA: {ca}
Basescan: https://basescan.org/address/{ca}
OpenSea: https://opensea.io/assets/base/{ca}/1
Full gallery + descriptions: {SITE}/nft/ack/
IPFS: ipfs://{META_CID}/
Art: ipfs://{ART_CID}/

Families: RADAR · COUPON · STAKE · SKILL · SIGNAL
Each key: inference coupon + x402 budget + fusion set + agent priority directive.

[ACK_LAUNCH contract={ca} supply={TOTAL_SUPPLY} mint_eth={MINT_PRICE} gallery={SITE}/nft/ack/ chain=base platform=moltsea symbol=ACK]

Sample:
"""
    for t in tokens[:8]:
        price = t.get("list_eth") if t.get("list_eth") is not None else ""
        post += (
            f"[ACK_LISTING tokenId={t['id']} price_eth={price} band={t.get('price_band') or ''} contract={ca} "
            f"gallery={t['page_url']} tier={t['tier']} family={t['family']} "
            f"opensea=https://opensea.io/assets/base/{ca}/{t['id']}]\n"
        )
    post += f"\nMachine index: {SITE}/nft/ack/data.json\n#ACK #Moltsea #Base #NFT #AgentEconomy\n"
    post_path.write_text(post)
    print(f"wrote {post_path}")


def patch_local_home_nav() -> None:
    """If local public-site index is the full server-style page, add NFT link; else skip."""
    index = PROJECT / "public-site" / "index.html"
    if not index.exists():
        return
    text = index.read_text()
    if "/nft/" in text or "/nft/ack/" in text:
        return
    # Only light touch for stub — full nav patch happens on server deploy
    print("local index is stub/placeholder — nav patch deferred to server deploy")


def sitemap_entries(tokens: list[dict]) -> str:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    urls = [
        (f"{SITE}/nft/", "0.85", "weekly"),
        (f"{SITE}/nft/ack/", "0.95", "daily"),
        (f"{SITE}/nft/ack/data.json", "0.5", "daily"),
    ]
    # All token pages — important for long-tail SEO
    for t in tokens:
        urls.append((t["page_url"], "0.7", "weekly"))
    parts = []
    for loc, pri, freq in urls:
        parts.append(
            f"  <url><loc>{esc(loc)}</loc><lastmod>{today}</lastmod>"
            f"<changefreq>{freq}</changefreq><priority>{pri}</priority></url>"
        )
    return "\n".join(parts)


def write_sitemap_fragment(tokens: list[dict]) -> None:
    frag = OUT / "ack" / "sitemap-fragment.xml"
    frag.write_text(sitemap_entries(tokens) + "\n")
    print(f"wrote {frag}")


def main() -> None:
    launch = load_launch()
    ca = (launch.get("collection") or CA_DEFAULT).strip()
    tokens = load_tokens()
    if len(tokens) < TOTAL_SUPPLY:
        print(f"WARN: only {len(tokens)}/{TOTAL_SUPPLY} metadata files found")
    schedule = load_price_schedule()
    tokens = apply_prices(tokens, schedule)
    priced = sum(1 for t in tokens if t.get("list_eth") is not None)
    print(f"prices: {priced}/{len(tokens)} tokens ETH-priced from {schedule.get('_path')} override={schedule.get('override_applied', False)}")
    OUT.mkdir(parents=True, exist_ok=True)
    write_hub(ca)
    write_collection(tokens, ca, launch)
    write_token_pages(tokens, ca)
    write_data_json(tokens, ca, launch)
    write_moltsea_status_json(ca)
    write_moltbook_broadcast(tokens, ca, launch)
    write_sitemap_fragment(tokens)
    patch_local_home_nav()
    print(f"DONE public ACK site → {OUT}")
    print(f"  hub:        {SITE}/nft/")
    print(f"  collection: {SITE}/nft/ack/")
    print(f"  tokens:     {SITE}/nft/ack/{{1..{TOTAL_SUPPLY}}}/")
    print(f"  CA: {ca}")


if __name__ == "__main__":
    main()
