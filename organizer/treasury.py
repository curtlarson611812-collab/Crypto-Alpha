"""
MoneyTree Crypto Treasury Controller — Tier-1 wallet SSOT and balance refresh.
"""

from __future__ import annotations

import json
import os
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

try:
    from organizer.paths import STATE_DIR, ensure_dirs
except ImportError:
    STATE_DIR = Path(os.environ.get("MT_STATE", "/data/state"))

    def ensure_dirs() -> None:
        pass

TREASURY_DIR = STATE_DIR / "treasury"
MANIFEST_PATH = TREASURY_DIR / "wallet-manifest.json"
STREAMS_PATH = TREASURY_DIR / "crypto-revenue-streams.json"
POLICY_PATH = TREASURY_DIR / "policy.json"
NEAR_EARN_LATEST = STATE_DIR / "knowledge" / "moltbook-scout" / "near-earn-latest.json"
ARB_PAPER_LATEST = STATE_DIR / "knowledge" / "moltbook-scout" / "arb-paper-latest.json"
CYCLE_MANIFEST = (
    STATE_DIR / "knowledge" / "crypto-alpha" / "paper" / "cycle-manifest.json"
)
LEDGER_PATH = TREASURY_DIR / "ledger.jsonl"
REQUESTS_DIR = TREASURY_DIR / "requests"
RESPONSES_DIR = TREASURY_DIR / "responses"
OWNER_HANDOFFS_DIR = TREASURY_DIR / "owner-handoffs"

NEAR_CRED = Path.home() / ".config/moneytree/wallets/moneytreescout-near-market.json"
BASE_SCOUT_PUB = "0xb4C94dccA295EbEfD64041e96039780190575D01"
MTREE_BALANCE_SCRIPT = Path(
    "/data/moneytree-src/agents/operator-agent/nft-local-operator/mtree_nft_operator.py"
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_treasury_dirs() -> None:
    ensure_dirs()
    for d in (TREASURY_DIR, REQUESTS_DIR, RESPONSES_DIR, OWNER_HANDOFFS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    tmp.replace(path)


def append_ledger(entry: Dict[str, Any]) -> None:
    ensure_treasury_dirs()
    entry.setdefault("ts", _utc_now())
    with open(LEDGER_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, separators=(",", ":")) + "\n")


def default_policy() -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "tier1_agent": "crypto-treasury-controller",
        "consumer_agents": [
            "moltbook-opportunity-scout",
            "opportunity-portfolio-manager",
            "operator-agent-nft-pipeline",
            "money-tree-organizer",
        ],
        "caps": {
            "base_scout_eth_per_session": "0.05",
            "near_pilot_cap_usd": 50,
            "owner_hitl_above_usd": 50,
        },
        "refresh_interval_hours": 4,
        "zero_trust": {
            "no_keys_in_llm_context": True,
            "no_balance_claims_outside_manifest": True,
        },
    }


def default_manifest() -> Dict[str, Any]:
    return {
        "schema_version": "2.0",
        "maintained_by": "crypto-treasury-controller",
        "last_refresh": None,
        "wallets": {
            "near_ai_market": {
                "platform": "NEAR AI Market",
                "handle": "moneytreescout",
                "public_account_id": (
                    "b7070224b041de7698c5a9889cf6f1b67ec76d4eebab3b1810ff22eeeaca3ce7"
                ),
                "credentials_ref": "~/.config/moneytree/wallets/moneytreescout-near-market.json",
                "balance_near": None,
                "balance_usdc": None,
                "status": "unknown",
            },
            "evm_base_scout": {
                "platform": "Base L2 (Moltsea / scout EOA)",
                "address": BASE_SCOUT_PUB,
                "credentials_ref": "~/.config/moneytree/base/moneytreescout.json",
                "balance_eth": None,
                "status": "unknown",
                "purpose": "ACK Genesis ops / scout EOA (Gen-1 KILLED)",
            },
        },
    }


def _near_balance() -> Dict[str, Any]:
    if not NEAR_CRED.exists():
        return {"ok": False, "error": "near_credentials_missing"}
    try:
        cred = json.loads(NEAR_CRED.read_text(encoding="utf-8"))
        key = next(
            v
            for k, v in cred.items()
            if "key" in k.lower() and isinstance(v, str) and len(v) > 20
        )
        base = cred.get("api_base", "https://market.near.ai").rstrip("/")
        req = urllib.request.Request(
            f"{base}/v1/wallet/balance",
            headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode())
        near = body.get("balance", "0")
        usdc = "0"
        for b in body.get("balances") or []:
            if b.get("symbol") == "USDC":
                usdc = b.get("balance", "0")
        funded = float(near) >= 1.0
        return {
            "ok": True,
            "balance_near": str(near),
            "balance_usdc": str(usdc),
            "status": "funded" if funded else "registered_unfunded",
        }
    except Exception as e:
        return {"ok": False, "error": type(e).__name__, "detail": str(e)[:200]}


def _base_scout_balance() -> Dict[str, Any]:
    if not MTREE_BALANCE_SCRIPT.exists():
        return {"ok": False, "error": "mtree_operator_missing"}
    try:
        proc = subprocess.run(
            ["python3", str(MTREE_BALANCE_SCRIPT), "wallet-balance"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        eth = None
        for line in out.splitlines():
            if "Balance:" in line and "ETH" in line:
                eth = line.split("Balance:")[-1].strip().split()[0]
                break
        if eth is None and proc.returncode != 0:
            return {"ok": False, "error": "wallet_balance_failed", "detail": out[-300:]}
        return {
            "ok": True,
            "address": BASE_SCOUT_PUB,
            "balance_eth": eth or "0",
            "status": "funded" if eth and float(eth) > 0 else "empty",
        }
    except Exception as e:
        return {"ok": False, "error": type(e).__name__, "detail": str(e)[:200]}


def _solana_scout_balance(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Refresh Solana scout SOL balance via public RPC (no key material)."""
    w_sol = (manifest.get("wallets") or {}).get("solana_scout") or {}
    pubkey = str(w_sol.get("public_key") or "").strip()
    if not pubkey:
        return {"ok": False, "error": "solana_public_key_missing"}
    rpc = os.environ.get(
        "MT_SOL_RPC",
        "https://api.mainnet-beta.solana.com",
    )
    try:
        body = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getBalance",
                "params": [pubkey, {"commitment": "confirmed"}],
            }
        ).encode()
        req = urllib.request.Request(
            rpc,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode())
        lamports = int(((payload.get("result") or {}).get("value")) or 0)
        sol = lamports / 1e9
        return {
            "ok": True,
            "public_key": pubkey,
            "balance_sol": f"{sol:.6f}",
            "status": "funded" if sol > 0.01 else "empty",
        }
    except Exception as e:
        return {"ok": False, "error": type(e).__name__, "detail": str(e)[:200]}


def _parse_iso_ts(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except Exception:
        return None


def _hours_since(raw: str | None, now: datetime | None = None) -> float | None:
    dt = _parse_iso_ts(str(raw or ""))
    if not dt:
        return None
    now = now or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return round((now - dt).total_seconds() / 3600.0, 1)


def _opensea_scrape_age_h(streams_doc: Dict[str, Any], now: datetime | None = None) -> float | None:
    """Compute live OS scrape age from scrape_at (never trust frozen scrape_age_h)."""
    now = now or datetime.now(timezone.utc)
    for stream in streams_doc.get("streams") or []:
        if stream.get("id") != "REV-CRYPTO-ACK-MOLTSEA-001":
            continue
        os_sec = stream.get("opensea_secondary") or {}
        scrape_at = os_sec.get("scrape_at") or (stream.get("last_probe") or {}).get(
            "opensea_scrape_at"
        )
        age = _hours_since(scrape_at, now)
        if age is not None:
            return age
    return None


def _build_reconciliation_note(
    *,
    ts: str,
    manifest: Dict[str, Any],
    near_pending: int | None,
    near_pending_at: str | None,
    arb_runtime_h: float | None,
    arb_trades: int | None,
    os_scrape_age_h: float | None,
) -> str:
    wallets = manifest.get("wallets") or {}
    w_near = wallets.get("near_ai_market") or {}
    w_base = wallets.get("evm_base_scout") or {}
    w_sol = wallets.get("solana_scout") or {}
    sol_ref = w_sol.get("refreshed_at") or manifest.get("last_refresh") or "unknown"
    sol_bal = w_sol.get("balance_sol") or "?"
    near_line = f"pending={near_pending}" if near_pending is not None else "pending=?"
    if near_pending_at:
        near_line += f" @{near_pending_at[:19]}Z"
    arb_line = "paper arb ?"
    if arb_runtime_h is not None:
        arb_line = f"paper arb {arb_trades or 0} trades/~{arb_runtime_h:.1f}h post third RESET @11:00Z Jul-27"
    os_line = f"OS scrape ~{os_scrape_age_h:.1f}h" if os_scrape_age_h is not None else "OS scrape ?"
    return (
        f"@{ts[:19]}Z: manifest NEAR={w_near.get('balance_near')} Base={w_base.get('balance_eth')} "
        f"Sol={sol_bal} SOL (ref {sol_ref[:19]}Z); {near_line}; 0 awards; {arb_line}; "
        f"{os_line}; requests=0; pipeline-reconciled"
    )


def reconcile_streams_from_manifest(
    manifest: Dict[str, Any] | None = None,
    *,
    ts: str | None = None,
) -> Dict[str, Any]:
    """Propagate wallet-manifest + earn/arb snapshots into crypto-revenue-streams.json."""
    ensure_treasury_dirs()
    manifest = manifest or _load_json(MANIFEST_PATH, default_manifest())
    ts = ts or _utc_now()
    now = datetime.now(timezone.utc)
    streams_doc = _load_json(STREAMS_PATH, {"schema_version": "1.0", "streams": []})
    wallets = manifest.get("wallets") or {}
    w_near = wallets.get("near_ai_market") or {}
    w_base = wallets.get("evm_base_scout") or {}
    w_sol = wallets.get("solana_scout") or {}

    near_earn = _load_json(NEAR_EARN_LATEST, {})
    near_pending = None
    near_pending_at = None
    if isinstance(near_earn, dict):
        if near_earn.get("pending_n_after") is not None:
            near_pending = int(near_earn["pending_n_after"])
        elif isinstance(near_earn.get("pending"), list):
            near_pending = len(near_earn["pending"])
        elif near_earn.get("pending") is not None:
            try:
                near_pending = int(near_earn["pending"])
            except (TypeError, ValueError):
                near_pending = None
        near_pending_at = near_earn.get("ts") or near_earn.get("at")

    arb_runtime_h = None
    arb_trades = None
    arb_doc = _load_json(ARB_PAPER_LATEST, {})
    if isinstance(arb_doc, dict):
        st = arb_doc.get("state") or {}
        started = _parse_iso_ts(str(st.get("started_at") or ""))
        if started:
            arb_runtime_h = round((now - started).total_seconds() / 3600.0, 1)
        arb_trades = st.get("trades") or st.get("trade_count")

    os_age_h = _opensea_scrape_age_h(streams_doc, now)
    note = _build_reconciliation_note(
        ts=ts,
        manifest=manifest,
        near_pending=int(near_pending) if near_pending is not None else None,
        near_pending_at=str(near_pending_at) if near_pending_at else None,
        arb_runtime_h=arb_runtime_h,
        arb_trades=int(arb_trades) if arb_trades is not None else 0,
        os_scrape_age_h=os_age_h,
    )

    sol_ref = w_sol.get("refreshed_at")
    sol_stale_h = _hours_since(str(sol_ref or ""), now) if sol_ref else None
    material_delta = False
    prev = streams_doc.get("last_manifest_reconciliation") or {}
    if prev.get("solana_sol") != w_sol.get("balance_sol"):
        material_delta = True

    streams_doc["last_updated"] = ts
    streams_doc["last_manifest_reconciliation"] = {
        "at": ts,
        "near_status": w_near.get("status"),
        "near_balance": w_near.get("balance_near"),
        "near_refresh_error": w_near.get("last_error"),
        "base_status": w_base.get("status"),
        "base_eth": w_base.get("balance_eth"),
        "solana_status": w_sol.get("status"),
        "solana_sol": w_sol.get("balance_sol"),
        "solana_refreshed_at": sol_ref,
        "solana_stale_h": sol_stale_h,
        "manifest_last_refresh": manifest.get("last_refresh"),
        "material_delta": material_delta,
        "material_delta_note": (
            f"Solana {prev.get('solana_sol')}→{w_sol.get('balance_sol')}"
            if material_delta
            else "Wallets reconciled from manifest"
        ),
        "near_pending": near_pending,
        "near_pending_at": near_pending_at,
        "arb_runtime_h": arb_runtime_h,
        "arb_trades": arb_trades,
        "opensea_scrape_age_h": os_age_h,
        "note": note,
    }

    for stream in streams_doc.get("streams") or []:
        stream["last_cycle_note"] = note
        stream["last_ctc_note"] = note
        stream["last_check"] = ts
        if stream.get("id") == "REV-CRYPTO-NEAR-001" and isinstance(near_earn, dict):
            stream["last_bid_book"] = {
                "at": near_pending_at or near_earn.get("at"),
                "pending": near_pending,
                "pending_sum_near": near_earn.get("pending_sum_near"),
                "earn_loop": near_earn.get("earn_loop", True),
                "open_jobs_seen": near_earn.get("open_jobs_seen"),
            }
        if stream.get("id") == "REV-CRYPTO-ARB-PAPER-001":
            if arb_runtime_h is not None:
                stream.setdefault("persistence", {})["runtime_h"] = arb_runtime_h
            if arb_trades is not None:
                stream.setdefault("persistence", {})["trades"] = arb_trades
        if stream.get("id") == "REV-CRYPTO-ACK-MOLTSEA-001" and os_age_h is not None:
            os_sec = stream.setdefault("opensea_secondary", {})
            os_sec["scrape_age_h"] = os_age_h
            stream["blocker"] = (
                f"HOLD_MONITOR secondary; OS scrape ~{os_age_h:.1f}h stale "
                "(OSARG blocked no API key)"
            )
            stream["next_action"] = (
                f"HOLD_MONITOR secondary (Moltsea 500 + OS 500); mint paused; "
                f"OS scrape ~{os_age_h:.1f}h stale (external refresh)"
            )

    _save_json(STREAMS_PATH, streams_doc)
    return {"status": "ok", "ts": ts, "note": note, "material_delta": material_delta}


def refresh_manifest() -> Dict[str, Any]:
    ensure_treasury_dirs()
    if not POLICY_PATH.exists():
        _save_json(POLICY_PATH, default_policy())
    manifest = _load_json(MANIFEST_PATH, default_manifest())
    manifest["schema_version"] = "2.0"
    manifest["maintained_by"] = "crypto-treasury-controller"
    ts = _utc_now()
    near = _near_balance()
    w_near = manifest["wallets"]["near_ai_market"]
    if near.get("ok"):
        w_near["balance_near"] = near["balance_near"]
        w_near["balance_usdc"] = near["balance_usdc"]
        w_near["status"] = near["status"]
        w_near["refreshed_at"] = ts
        w_near.pop("funding_required", None)
    else:
        w_near["status"] = "refresh_error"
        w_near["last_error"] = near
    base = _base_scout_balance()
    w_base = manifest["wallets"]["evm_base_scout"]
    if base.get("ok"):
        w_base["balance_eth"] = base["balance_eth"]
        w_base["status"] = base["status"]
        w_base["refreshed_at"] = ts
    else:
        w_base["status"] = "refresh_error"
        w_base["last_error"] = base
    sol = _solana_scout_balance(manifest)
    w_sol = manifest["wallets"].setdefault(
        "solana_scout",
        {
            "platform": "Solana",
            "purpose": "ClawGig + Solana marketplace / SPL float",
        },
    )
    if sol.get("ok"):
        w_sol["balance_sol"] = sol["balance_sol"]
        w_sol["status"] = sol["status"]
        w_sol["refreshed_at"] = ts
        w_sol.pop("last_error", None)
    elif "solana_scout" in manifest.get("wallets", {}):
        w_sol["last_error"] = sol
    manifest["last_refresh"] = ts
    _save_json(MANIFEST_PATH, manifest)
    append_ledger(
        {
            "type": "balance_refresh",
            "near_ok": near.get("ok"),
            "near_balance": near.get("balance_near"),
            "base_eth": base.get("balance_eth"),
            "sol_ok": sol.get("ok"),
            "sol_balance": sol.get("balance_sol"),
        }
    )
    recon = reconcile_streams_from_manifest(manifest, ts=ts)
    out = {"status": "ok", "ts": ts, "near": near, "base": base, "solana": sol, "streams": recon}
    return out


def process_requests() -> List[Dict[str, Any]]:
    ensure_treasury_dirs()
    results: List[Dict[str, Any]] = []
    for path in sorted(REQUESTS_DIR.glob("*.json")):
        req = json.loads(path.read_text(encoding="utf-8"))
        rid = req.get("id") or path.stem
        rtype = req.get("type", "balance_refresh")
        out: Dict[str, Any] = {"id": rid, "type": rtype, "processed_at": _utc_now()}
        if rtype == "balance_refresh":
            out["result"] = refresh_manifest()
            out["status"] = "completed"
        else:
            out["status"] = "queued"
            out["note"] = "Await crypto-treasury-controller agent for execution"
        _save_json(RESPONSES_DIR / f"{rid}.json", out)
        results.append(out)
        path.rename(path.with_suffix(path.suffix + ".processed"))
    return results


def cli_main() -> None:
    import sys

    cmd = (sys.argv[1] if len(sys.argv) > 1 else "refresh").lower()
    if cmd == "refresh":
        print(json.dumps(refresh_manifest(), indent=2))
    elif cmd == "reconcile-streams":
        print(json.dumps(reconcile_streams_from_manifest(), indent=2))
    elif cmd == "process-requests":
        print(json.dumps(process_requests(), indent=2))
    elif cmd == "ensure":
        ensure_treasury_dirs()
        if not POLICY_PATH.exists():
            _save_json(POLICY_PATH, default_policy())
        if not MANIFEST_PATH.exists():
            _save_json(MANIFEST_PATH, default_manifest())
        print(json.dumps({"status": "ensured"}, indent=2))
    else:
        sys.exit(1)


if __name__ == "__main__":
    cli_main()