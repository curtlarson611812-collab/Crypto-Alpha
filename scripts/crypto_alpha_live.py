#!/usr/bin/env python3
"""Live meme execution — real on-chain swaps mirroring paper FAUCET_ON signals.

Primary purpose: debug live execution (Jupiter/ParaSwap, signing, fills) at small
scale before funding larger capital. Paper cycle 2 runs in parallel as signal
generator only; live book is separate.

Sizing: percentage of current wallet balance (not fixed caps).
"""
from __future__ import annotations

import base64
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from eth_account import Account
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction
from web3 import Web3

ROOT = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
LIVE_DIR = ROOT / "live"
CONFIG_PATH = LIVE_DIR / "config.json"
WALLET_CACHE_PATH = LIVE_DIR / "wallet-cache.json"
LIVE_BOOK_PATH = LIVE_DIR / "meme-book.json"
PAPER_BOOK_PATH = ROOT / "paper" / "meme-book.json"
WALLET_MANIFEST = Path(
    os.environ.get("MT_WALLET_MANIFEST", "/data/state/treasury/wallet-manifest.json")
)
LESSONS = ROOT / "lessons.jsonl"

# ParaSwap / Base constants
BASE_CHAIN_ID = 8453
NATIVE_ETH = "0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE"
PARASWAP_PRICES = "https://apiv5.paraswap.io/prices"
PARASWAP_TX = f"https://apiv5.paraswap.io/transactions/{BASE_CHAIN_ID}"
BASE_RPC = os.environ.get("BASE_RPC_URL", "https://mainnet.base.org")
SOL_RPC = os.environ.get("SOL_RPC_URL", "https://api.mainnet-beta.solana.com")
SOL_MINT = "So11111111111111111111111111111111111111112"
# quote-api.jup.ag/v6 DNS dead on this host — use lite-api / api.jup.ag swap v1
JUPITER_ENDPOINTS = (
    ("https://lite-api.jup.ag/swap/v1", "lite-api"),
    ("https://api.jup.ag/swap/v1", "api.jup.ag"),
)
TRADE_LOG = LIVE_DIR / "trade-log.jsonl"
MONITOR_PATH = LIVE_DIR / "monitor.json"


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text())


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def halt_live(reason: str, *, pnl_sol: Optional[float] = None, symbol: Optional[str] = None) -> Dict[str, Any]:
    """Stop new live buys after a losing round-trip; sells still run to flatten."""
    cfg = load_config()
    cfg["halted"] = True
    cfg["halt_at"] = iso()
    cfg["halt_reason"] = reason
    if pnl_sol is not None:
        cfg["halt_pnl_sol"] = round(pnl_sol, 6)
    if symbol:
        cfg["halt_symbol"] = symbol
    save_json(CONFIG_PATH, cfg)
    mon = load_monitor()
    mon["status"] = "halted_on_loss"
    mon["halt_reason"] = reason
    mon["halt_at"] = cfg["halt_at"]
    save_monitor(mon)
    append_lesson(f"LIVE HALT {reason}" + (f" {symbol} pnl={pnl_sol:.4f} SOL" if pnl_sol is not None else ""))
    return cfg


def is_halted(cfg: Dict[str, Any]) -> bool:
    return bool(cfg.get("halted"))


def _entry_lamports(live_pos: Dict[str, Any]) -> int:
    """Original entry cost in lamports; falls back to spend_estimate if book incomplete."""
    es = live_pos.get("entry_spend") or {}
    if es.get("lamports") is not None:
        return int(es["lamports"])
    if es.get("sol") is not None:
        return int(float(es["sol"]) * 1e9)
    est = live_pos.get("spend_estimate")
    if est is not None:
        return int(float(est) * 1e9)
    return 0


def _should_halt_on_loss(
    cfg: Dict[str, Any],
    pnl_sol: Optional[float],
    live_pos: Dict[str, Any],
    close_info: Optional[Dict[str, Any]],
) -> bool:
    """Halt on meaningful losses only — skip fee/slippage noise (e.g. TOESCOIN -0.003 SOL on paper drip win)."""
    if not cfg.get("halt_on_loss", True):
        return False
    if pnl_sol is None:
        return False
    pnl = float(pnl_sol)
    if pnl >= 0:
        return False
    min_sol = float(cfg.get("halt_min_loss_sol") or 0.015)
    if abs(pnl) < min_sol:
        return False
    entry_sol = _entry_lamports(live_pos) / 1e9
    if entry_sol > 0:
        # Pilot positions (~0.24 SOL) see 1–3% round-trip fee/slippage drag; pct gate is primary.
        min_pct = float(cfg.get("halt_min_loss_pct") or 0.08)
        if abs(pnl) / entry_sol < min_pct:
            return False
    paper_pnl = (close_info or {}).get("pnl_usdc")
    if paper_pnl is not None and float(paper_pnl) > 0:
        return False
    return True


def default_config() -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "enabled": False,
        "execute_swaps": False,
        "mode": "OBSERVE",
        "wallet_ref": "evm_base_scout",
        "chain_allowlist": ["base", "solana"],
        "allowed_entry_phases": ["FAUCET_ON"],
        "allowed_entry_patterns": ["boost_faucet"],
        "max_open_positions": 3,
        "position_size_pct": 0.315,
        "target_position_size_pct": 0.315,
        "gas_reserve_pct": 0.05,
        "halt_on_loss": True,
        "halt_min_loss_sol": 0.015,
        "halt_min_loss_pct": 0.08,
        "halted": False,
        "min_spend_sol": 0.01,
        "min_spend_eth": 0.002,
        "max_entry_age_min": 20,
        "min_pair_age_min": 30,
        "scale_out_frac": 0.6,
        "slippage_bps": 150,
        "mirror_paper_only": True,
        # Live-native exits while paper still open (mark loop ~1m)
        "live_divergence_stop_enabled": True,
        "live_divergence_stop_pct": -12.0,
        "live_stale_take_profit_enabled": True,
        "live_stale_take_profit_min_live_pct": 3.0,
        "live_stale_take_profit_max_paper_pct": -2.0,
        "live_stale_take_profit_min_gap_pct": 5.0,
        "live_stale_take_profit_min_age_h": 1.0,
        "live_stale_take_profit_phases": ["MIXED", "SLOWING", "DRIP"],
        "owner_authorized_at": None,
        "notes": "Set enabled+execute_swaps after owner review. Paper cycle 2 runs in parallel.",
    }


def load_config() -> Dict[str, Any]:
    cfg = load_json(CONFIG_PATH)
    if not isinstance(cfg, dict):
        cfg = default_config()
        save_json(CONFIG_PATH, cfg)
    return cfg


def empty_live_book() -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "started_at": iso(),
        "wallet_ref": "evm_base_scout",
        "open": [],
        "closed": [],
        "mirrored_paper_ids": [],
        "stats": {"trades": 0, "wins": 0, "losses": 0, "net_pnl_eth": 0.0},
        "pending_actions": [],
    }


def load_live_book() -> Dict[str, Any]:
    book = load_json(LIVE_BOOK_PATH)
    return book if isinstance(book, dict) else empty_live_book()


def _effective_spend_pct(cfg: Dict[str, Any]) -> float:
    """Per-trade spend fraction: cap by gas reserve and equal slots across max_open_positions."""
    pos_pct = float(cfg.get("position_size_pct") or 0.10)
    gas_pct = float(cfg.get("gas_reserve_pct") or 0.05)
    max_pos = max(1, int(cfg.get("max_open_positions") or 3))
    wallet_cap = max(0.0, 1.0 - gas_pct)
    slot_cap = wallet_cap / max_pos
    return min(pos_pct, wallet_cap, slot_cap)


def position_spend_lamports(balance_lamports: int, cfg: Dict[str, Any]) -> int:
    """Spend effective_spend_pct of current wallet balance (slot + gas aware)."""
    effective_pct = _effective_spend_pct(cfg)
    spend = int(balance_lamports * effective_pct)
    floor = int(float(cfg.get("min_spend_sol") or 0.01) * 1_000_000_000)
    if spend < floor:
        raise RuntimeError(
            f"spend {spend/1e9:.4f} SOL below min {floor/1e9:.4f} SOL "
            f"(balance={balance_lamports/1e9:.4f}, pct={effective_pct:.0%})"
        )
    return spend


def position_spend_wei(balance_wei: int, cfg: Dict[str, Any]) -> int:
    """ETH/Base sizing — same slot + gas model as Solana."""
    effective_pct = _effective_spend_pct(cfg)
    spend = int(balance_wei * effective_pct)
    floor = Web3.to_wei(float(cfg.get("min_spend_eth") or 0.002), "ether")
    if spend < floor:
        raise RuntimeError(
            f"spend below min ETH floor (balance={Web3.from_wei(balance_wei,'ether'):.6f}, pct={effective_pct:.0%})"
        )
    return spend


def sizing_preview(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Human-readable sizing for status / debug."""
    pos_pct = float(cfg.get("position_size_pct") or 0.10)
    gas_pct = float(cfg.get("gas_reserve_pct") or 0.05)
    max_pos = max(1, int(cfg.get("max_open_positions") or 3))
    effective_pct = _effective_spend_pct(cfg)
    slot_cap = (1.0 - gas_pct) / max_pos
    out: Dict[str, Any] = {
        "position_size_pct": pos_pct,
        "target_position_size_pct": cfg.get("target_position_size_pct"),
        "gas_reserve_pct": gas_pct,
        "max_open_positions": max_pos,
        "slot_cap_pct": round(slot_cap, 4),
        "effective_spend_pct": effective_pct,
    }
    try:
        sol_bal = sol_balance_lamports(solana_scout_pubkey())
        out["sol_balance"] = round(sol_bal / 1e9, 6)
        out["sol_spend_estimate"] = round(sol_bal * effective_pct / 1e9, 6)
    except Exception as exc:
        out["sol_error"] = str(exc)
    try:
        w3 = Web3(Web3.HTTPProvider(BASE_RPC))
        eth_bal = eth_balance_wei(w3, scout_address(cfg))
        out["eth_balance"] = float(Web3.from_wei(eth_bal, "ether"))
        out["eth_spend_estimate"] = float(Web3.from_wei(int(eth_bal * effective_pct), "ether"))
    except Exception as exc:
        out["eth_error"] = str(exc)
    return out


def solana_scout_pubkey() -> str:
    manifest = load_json(WALLET_MANIFEST, {})
    w = (manifest.get("wallets") or {}).get("solana_scout") or {}
    return str(w.get("public_key") or "")


def load_solana_keypair() -> Tuple[str, Keypair]:
    manifest = load_json(WALLET_MANIFEST, {})
    w = (manifest.get("wallets") or {}).get("solana_scout") or {}
    cred_ref = os.path.expanduser(str(w.get("credentials_ref") or ""))
    if not cred_ref or not Path(cred_ref).is_file():
        raise RuntimeError("solana credentials_ref missing")
    data = json.loads(Path(cred_ref).read_text())
    raw = data.get("secret_key_bytes")
    if not isinstance(raw, list) or len(raw) < 64:
        raise RuntimeError("solana keyfile missing secret_key_bytes")
    kp = Keypair.from_bytes(bytes(raw[:64]))
    return str(kp.pubkey()), kp


def sol_rpc(method: str, params: List[Any]) -> Any:
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    r = requests.post(SOL_RPC, json=body, timeout=20)
    r.raise_for_status()
    data = r.json()
    if data.get("error"):
        raise RuntimeError(f"solana rpc error: {data['error']}")
    return data.get("result")


def sol_balance_lamports(pubkey: str) -> int:
    return int(sol_rpc("getBalance", [pubkey, {"commitment": "confirmed"}])["value"])


def sol_token_balance_raw(owner: str, mint: str) -> int:
    result = sol_rpc(
        "getTokenAccountsByOwner",
        [
            owner,
            {"mint": mint},
            {"encoding": "jsonParsed", "commitment": "confirmed"},
        ],
    )
    accounts = result.get("value") or []
    if not accounts:
        return 0
    info = accounts[0]["account"]["data"]["parsed"]["info"]["tokenAmount"]
    return int(info["amount"])


def jupiter_quote(input_mint: str, output_mint: str, amount: int, slippage_bps: int) -> Dict[str, Any]:
    params = {
        "inputMint": input_mint,
        "outputMint": output_mint,
        "amount": str(amount),
        "slippageBps": str(slippage_bps),
    }
    errors: List[str] = []
    for base, label in JUPITER_ENDPOINTS:
        try:
            r = requests.get(f"{base}/quote", params=params, timeout=25)
            r.raise_for_status()
            data = r.json()
            if not data.get("outAmount"):
                raise RuntimeError(f"no route: {data}")
            data["_jupiter_endpoint"] = label
            return data
        except Exception as exc:
            errors.append(f"{label}: {exc}")
    raise RuntimeError("jupiter quote failed: " + " | ".join(errors))


def jupiter_swap_tx(quote: Dict[str, Any], user_pubkey: str) -> bytes:
    body = {
        "quoteResponse": {k: v for k, v in quote.items() if not str(k).startswith("_")},
        "userPublicKey": user_pubkey,
        "wrapAndUnwrapSol": True,
        "dynamicComputeUnitLimit": True,
        "prioritizationFeeLamports": "auto",
    }
    endpoint = quote.get("_jupiter_endpoint")
    order = list(JUPITER_ENDPOINTS)
    if endpoint:
        order.sort(key=lambda x: 0 if x[1] == endpoint else 1)
    errors: List[str] = []
    for base, label in order:
        try:
            r = requests.post(f"{base}/swap", json=body, timeout=30)
            r.raise_for_status()
            payload = r.json()
            if payload.get("simulationError"):
                raise RuntimeError(f"simulation failed: {payload['simulationError']}")
            swap_tx = payload.get("swapTransaction")
            if not swap_tx:
                raise RuntimeError(f"swap missing tx: {payload}")
            return base64.b64decode(swap_tx)
        except Exception as exc:
            errors.append(f"{label}: {exc}")
    raise RuntimeError("jupiter swap failed: " + " | ".join(errors))


def send_solana_swap(kp: Keypair, tx_bytes: bytes) -> str:
    raw = VersionedTransaction.from_bytes(tx_bytes)
    signed = VersionedTransaction(raw.message, [kp])
    encoded = base64.b64encode(bytes(signed)).decode()
    sig = sol_rpc(
        "sendTransaction",
        [encoded, {"encoding": "base64", "skipPreflight": False, "maxRetries": 3}],
    )
    return str(sig)


def scout_address(cfg: Dict[str, Any]) -> str:
    manifest = load_json(WALLET_MANIFEST, {})
    wallets = manifest.get("wallets") or {}
    ref = str(cfg.get("wallet_ref") or "evm_base_scout")
    w = wallets.get(ref) or {}
    return str(w.get("address") or "")


def load_scout_account() -> Tuple[str, Account]:
    manifest = load_json(WALLET_MANIFEST, {})
    w = (manifest.get("wallets") or {}).get("evm_base_scout") or {}
    cred_ref = os.path.expanduser(str(w.get("credentials_ref") or ""))
    if not cred_ref or not Path(cred_ref).is_file():
        raise RuntimeError("scout credentials_ref missing")
    data = json.loads(Path(cred_ref).read_text())
    pk = data.get("privateKey") or data.get("private_key")
    if not pk:
        raise RuntimeError("scout keyfile has no privateKey")
    acct = Account.from_key(pk)
    return str(acct.address), acct


def eth_balance_wei(w3: Web3, address: str) -> int:
    return int(w3.eth.get_balance(Web3.to_checksum_address(address)))


def paraswap_quote(
    src: str,
    dest: str,
    amount_wei: int,
    src_decimals: int,
    dest_decimals: int,
    side: str,
    user: str,
) -> Dict[str, Any]:
    params = {
        "srcToken": src,
        "destToken": dest,
        "amount": str(amount_wei),
        "srcDecimals": str(src_decimals),
        "destDecimals": str(dest_decimals),
        "side": side,
        "network": str(BASE_CHAIN_ID),
        "userAddress": user,
    }
    r = requests.get(PARASWAP_PRICES, params=params, timeout=20)
    r.raise_for_status()
    data = r.json()
    if not data.get("priceRoute"):
        raise RuntimeError(f"paraswap no route: {data}")
    return data


def paraswap_build_tx(price_route: Dict[str, Any], user: str, slippage_bps: int) -> Dict[str, Any]:
    body = {
        "srcToken": price_route["priceRoute"]["srcToken"],
        "destToken": price_route["priceRoute"]["destToken"],
        "srcAmount": price_route["priceRoute"]["srcAmount"],
        "destAmount": price_route["priceRoute"]["destAmount"],
        "priceRoute": price_route["priceRoute"],
        "userAddress": user,
        "slippage": slippage_bps,
        "partner": "moneytree",
    }
    r = requests.post(PARASWAP_TX, json=body, timeout=25)
    r.raise_for_status()
    return r.json()


def send_swap_tx(w3: Web3, account: Account, tx_data: Dict[str, Any]) -> str:
    tx = {
        "from": account.address,
        "to": Web3.to_checksum_address(tx_data["to"]),
        "data": tx_data["data"],
        "value": int(tx_data.get("value") or 0),
        "chainId": BASE_CHAIN_ID,
        "nonce": w3.eth.get_transaction_count(account.address),
    }
    if tx_data.get("gas"):
        tx["gas"] = int(tx_data["gas"])
    else:
        tx["gas"] = int(w3.eth.estimate_gas(tx))
    tx["maxFeePerGas"] = w3.eth.gas_price * 2
    tx["maxPriorityFeePerGas"] = w3.to_wei(0.001, "gwei")
    signed = account.sign_transaction(tx)
    h = w3.eth.send_raw_transaction(signed.raw_transaction)
    return h.hex()


def token_decimals(w3: Web3, token: str) -> int:
    if token.lower() == NATIVE_ETH.lower():
        return 18
    abi = [{"constant": True, "inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}], "type": "function"}]
    c = w3.eth.contract(address=Web3.to_checksum_address(token), abi=abi)
    return int(c.functions.decimals().call())


def token_balance_raw(w3: Web3, token: str, owner: str) -> int:
    abi = [{"constant": True, "inputs": [{"name": "_owner", "type": "address"}], "name": "balanceOf", "outputs": [{"name": "balance", "type": "uint256"}], "type": "function"}]
    c = w3.eth.contract(address=Web3.to_checksum_address(token), abi=abi)
    return int(c.functions.balanceOf(Web3.to_checksum_address(owner)).call())


def gates_ok(paper_pos: Dict[str, Any], cfg: Dict[str, Any]) -> Tuple[bool, str]:
    chain = str(paper_pos.get("chain") or "")
    if chain not in (cfg.get("chain_allowlist") or ["base", "solana"]):
        return False, f"chain {chain} not allowlisted"
    opened = str(paper_pos.get("opened_at") or "")
    if opened:
        try:
            age_min = (datetime.now(timezone.utc) - datetime.fromisoformat(opened.replace("Z", "+00:00"))).total_seconds() / 60.0
            max_age = float(cfg.get("max_entry_age_min") or 20)
            if age_min > max_age:
                return False, f"entry age {age_min:.1f}m > max {max_age}m"
        except Exception:
            pass
    phase = paper_pos.get("entry_phase") or (paper_pos.get("entry_velocity") or {}).get("phase")
    allowed_phases = cfg.get("allowed_entry_phases") or ["FAUCET_ON"]
    if phase not in allowed_phases:
        return False, f"phase {phase} not in {allowed_phases}"
    # Use entry_pattern (stable) before path tag like boost_faucet+scaled
    pattern = str(paper_pos.get("entry_pattern") or paper_pos.get("pattern") or "").split("+")[0]
    allowed_pat = cfg.get("allowed_entry_patterns") or ["boost_faucet"]
    if pattern not in allowed_pat:
        return False, f"pattern {pattern} not in {allowed_pat}"
    # Block ultra-fresh pairs on live (kieth rug: pair_age 0.7m at sense → stop -33% on remainder)
    min_pair_age = float(cfg.get("min_pair_age_min") or 0)
    if min_pair_age > 0:
        vel = paper_pos.get("entry_velocity") or (paper_pos.get("entry_features") or {}).get("velocity") or {}
        pair_age = float(vel.get("pair_age_min") or 0)
        if pair_age < min_pair_age:
            return False, f"pair age {pair_age:.1f}m < min {min_pair_age}m (live gate)"
    return True, "ok"


def append_lesson(summary: str) -> None:
    row = {"ts": iso(), "kind": "live_pilot", "summary": summary}
    with LESSONS.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def default_monitor() -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "target_trades": 10,
        "started_at": iso(),
        "buys_sent": 0,
        "sells_sent": 0,
        "round_trips_completed": 0,
        "errors": [],
        "last_action": None,
        "status": "monitoring",
    }


def load_monitor() -> Dict[str, Any]:
    m = load_json(MONITOR_PATH)
    return m if isinstance(m, dict) else default_monitor()


def save_monitor(m: Dict[str, Any]) -> None:
    save_json(MONITOR_PATH, m)


def log_trade_event(event: Dict[str, Any]) -> None:
    LIVE_DIR.mkdir(parents=True, exist_ok=True)
    row = {"ts": iso(), **event}
    with TRADE_LOG.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def update_monitor_from_sync(out: Dict[str, Any]) -> Dict[str, Any]:
    """Track first N live trades; record errors for debugging."""
    mon = load_monitor()
    target = int(mon.get("target_trades") or 10)
    for act in out.get("actions") or []:
        log_trade_event(act)
        mon["last_action"] = act
        st = act.get("status")
        if st == "sent":
            if act.get("type") == "buy":
                mon["buys_sent"] = int(mon.get("buys_sent") or 0) + 1
            elif act.get("type") == "sell":
                mon["sells_sent"] = int(mon.get("sells_sent") or 0) + 1
                mon["round_trips_completed"] = int(mon.get("round_trips_completed") or 0) + 1
                if act.get("pnl_sol") is not None:
                    pnl = float(act["pnl_sol"])
                    mon["net_pnl_sol"] = round(float(mon.get("net_pnl_sol") or 0) + pnl, 6)
                    if pnl >= 0:
                        mon["wins"] = int(mon.get("wins") or 0) + 1
                    else:
                        mon["losses"] = int(mon.get("losses") or 0) + 1
        elif st == "error":
            err = {
                "ts": iso(),
                "type": act.get("type"),
                "symbol": act.get("symbol"),
                "paper_id": act.get("paper_id"),
                "error": act.get("error"),
            }
            mon.setdefault("errors", []).append(err)
            mon["errors"] = mon["errors"][-50:]
    rt = int(mon.get("round_trips_completed") or 0)
    cfg = load_config()
    if cfg.get("halted") or mon.get("status") == "halted_on_loss":
        mon["status"] = "halted_on_loss"
        mon["halt_reason"] = mon.get("halt_reason") or cfg.get("halt_reason")
        mon["halt_at"] = mon.get("halt_at") or cfg.get("halt_at")
    elif rt < target:
        mon["status"] = "monitoring"
    else:
        mon["status"] = "target_reached"
    mon["updated_at"] = iso()
    save_monitor(mon)
    out["monitor"] = {
        "buys_sent": mon.get("buys_sent"),
        "sells_sent": mon.get("sells_sent"),
        "round_trips_completed": rt,
        "target_trades": target,
        "status": mon.get("status"),
        "wins": mon.get("wins", 0),
        "losses": mon.get("losses", 0),
        "net_pnl_sol": mon.get("net_pnl_sol", 0),
        "error_count": len(mon.get("errors") or []),
    }
    return mon


def sol_confirm_tx(signature: str, timeout_s: float = 45.0) -> bool:
    """Poll until transaction confirmed or timeout."""
    import time

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        result = sol_rpc(
            "getSignatureStatuses",
            [[signature], {"searchTransactionHistory": True}],
        )
        statuses = (result or {}).get("value") or []
        if statuses and statuses[0]:
            conf = statuses[0].get("confirmationStatus")
            if conf in ("confirmed", "finalized"):
                if statuses[0].get("err"):
                    raise RuntimeError(f"tx failed on-chain: {statuses[0]['err']}")
                return True
        time.sleep(2.0)
    return False


def sync_live_from_paper(*, dry_run: bool = False) -> Dict[str, Any]:
    """Mirror paper book opens/closes on Base when config allows."""
    cfg = load_config()
    live = load_live_book()
    paper = load_json(PAPER_BOOK_PATH, {"open": [], "closed": []})
    out: Dict[str, Any] = {
        "ts": iso(),
        "enabled": bool(cfg.get("enabled")),
        "execute_swaps": bool(cfg.get("execute_swaps")),
        "halted": is_halted(cfg),
        "actions": [],
        "skipped": [],
    }

    if not cfg.get("enabled"):
        out["status"] = "disabled"
        return out

    mirrored = set(live.get("mirrored_paper_ids") or [])
    buys_blocked = is_halted(cfg)

    # --- detect new paper opens to mirror ---
    for pos in paper.get("open") or []:
        pid = str(pos.get("id") or "")
        if not pid or pid in mirrored:
            continue
        if buys_blocked:
            out["skipped"].append({"paper_id": pid, "symbol": pos.get("symbol"), "reason": "halted_on_loss"})
            continue
        ok, reason = gates_ok(pos, cfg)
        if not ok:
            out["skipped"].append({"paper_id": pid, "symbol": pos.get("symbol"), "reason": reason})
            continue
        if len(live.get("open") or []) >= int(cfg.get("max_open_positions") or 5):
            out["skipped"].append({"paper_id": pid, "reason": "max_open_positions"})
            continue
        action = {
            "type": "buy",
            "paper_id": pid,
            "chain": pos.get("chain"),
            "token": pos.get("token"),
            "symbol": pos.get("symbol"),
            "pattern": pos.get("pattern"),
            "entry_phase": pos.get("entry_phase"),
            "sizing": sizing_preview(cfg),
        }
        if dry_run or not cfg.get("execute_swaps"):
            action["status"] = "dry_run"
            live.setdefault("pending_actions", []).append(action)
            out["actions"].append(action)
            continue
        try:
            result = _execute_buy(cfg, pos)
            tx_hash = result["tx_hash"]
            confirmed = False
            if str(pos.get("chain")) == "solana":
                confirmed = sol_confirm_tx(tx_hash, timeout_s=60.0)
            action["status"] = "sent"
            action["tx_hash"] = tx_hash
            action["confirmed"] = confirmed
            action["entry_spend"] = result.get("entry_spend")
            sizing = action.get("sizing") or sizing_preview(cfg)
            chain_str = str(pos.get("chain") or "")
            if chain_str == "solana":
                spend_est = sizing.get("sol_spend_estimate")
            else:
                spend_est = sizing.get("eth_spend_estimate")
            live_pos = {
                "paper_id": pid,
                "chain": pos.get("chain"),
                "token": pos.get("token"),
                "symbol": pos.get("symbol"),
                "pattern": pos.get("pattern"),
                "opened_at": iso(),
                "entry_tx": tx_hash,
                "spend_pct": float(cfg.get("position_size_pct") or 0.10),
                "entry_spend": result.get("entry_spend"),
                "spend_estimate": spend_est,
            }
            if not (live_pos.get("entry_spend") or {}).get("lamports") and str(pos.get("chain")) == "solana":
                raise RuntimeError("buy succeeded but entry_spend missing — refuse to track position")
            live.setdefault("open", []).append(live_pos)
            mirrored.add(pid)
            append_lesson(f"LIVE BUY {pos.get('symbol')} paper={pid} tx={tx_hash}")
        except Exception as exc:
            action["status"] = "error"
            action["error"] = str(exc)
        out["actions"].append(action)

    # --- mirror paper scale_out → partial live sell (keep remainder for drip/stop path) ---
    paper_open_map = {str(p.get("id")): p for p in (paper.get("open") or [])}
    scale_frac_default = float((paper.get("rules") or {}).get("scale_out_frac") or 0.5)

    for lpos in list(live.get("open") or []):
        pid = str(lpos.get("paper_id") or "")
        ppos = paper_open_map.get(pid)
        if not ppos or lpos.get("scaled_out") or not ppos.get("scaled_out"):
            continue
        frac = float(cfg.get("scale_out_frac") or scale_frac_default)
        action = {
            "type": "scale_out",
            "paper_id": pid,
            "symbol": lpos.get("symbol"),
            "scale_frac": frac,
        }
        if dry_run or not cfg.get("execute_swaps"):
            action["status"] = "dry_run"
            out["actions"].append(action)
            continue
        try:
            result = _execute_scale_out(cfg, lpos, frac)
            tx_hash = result["tx_hash"]
            confirmed = False
            if str(lpos.get("chain")) == "solana":
                confirmed = sol_confirm_tx(tx_hash, timeout_s=60.0)
            action["status"] = "sent"
            action["tx_hash"] = tx_hash
            action["confirmed"] = confirmed
            action["partial_pnl_sol"] = (result.get("pnl") or {}).get("sol")
            lpos["scaled_out"] = True
            lpos["scale_out_frac"] = frac
            lpos["scale_out_tx"] = tx_hash
            lpos["partial_pnl"] = result.get("pnl")
            lpos["partial_proceeds"] = result.get("proceeds")
            lpos["remaining_entry_spend"] = result.get("remaining_entry_spend")
            append_lesson(
                f"LIVE SCALE_OUT {lpos.get('symbol')} paper={pid} frac={frac:.0%} tx={tx_hash}"
            )
        except Exception as exc:
            action["status"] = "error"
            action["error"] = str(exc)
        out["actions"].append(action)

    # --- live-native protective exits (paper may still be open) ---
    for lpos in list(live.get("open") or []):
        pid = str(lpos.get("paper_id") or "")
        ppos = paper_open_map.get(pid)
        if not ppos:
            continue
        mark = _live_roundtrip_mark(cfg, lpos)
        exit_reason = _live_protective_exit_reason(cfg, lpos, ppos, mark)
        if not exit_reason:
            continue
        action = {
            "type": "sell",
            "paper_id": pid,
            "symbol": lpos.get("symbol"),
            "live_exit_reason": exit_reason,
            "live_mark": mark,
            "paper_unrealized_pct": ppos.get("unrealized_pct"),
        }
        if dry_run or not cfg.get("execute_swaps"):
            action["status"] = "dry_run"
            out["actions"].append(action)
            continue
        try:
            closed = _close_live_position(
                cfg, live, lpos, exit_reason=exit_reason, close_info=ppos, dry_run=False
            )
            action.update(closed)
            if action.get("halted"):
                out["halted"] = True
                out["halt_reason"] = "loss_on_round_trip"
        except Exception as exc:
            action["status"] = "error"
            action["error"] = str(exc)
        out["actions"].append(action)

    # --- detect paper closes → sell live ---
    paper_open_ids = {str(p.get("id")) for p in (paper.get("open") or [])}
    for lpos in list(live.get("open") or []):
        pid = str(lpos.get("paper_id") or "")
        if pid in paper_open_ids:
            continue
        close_info = _find_paper_close(paper, pid)
        action = {"type": "sell", "paper_id": pid, "symbol": lpos.get("symbol")}
        if dry_run or not cfg.get("execute_swaps"):
            action["status"] = "dry_run"
            out["actions"].append(action)
            continue
        try:
            closed = _close_live_position(
                cfg,
                live,
                lpos,
                exit_reason=str((close_info or {}).get("exit_reason") or "paper_close"),
                close_info=close_info,
                dry_run=False,
            )
            action.update(closed)
            if action.get("halted"):
                out["halted"] = True
                out["halt_reason"] = "loss_on_round_trip"
        except Exception as exc:
            action["status"] = "error"
            action["error"] = str(exc)
        out["actions"].append(action)

    live["mirrored_paper_ids"] = sorted(mirrored)
    live["pending_actions"] = []  # clear stale dry-run queue
    save_json(LIVE_BOOK_PATH, live)
    update_monitor_from_sync(out)
    out["status"] = "ok"
    out["live_open_n"] = len(live.get("open") or [])
    try:
        write_wallet_cache()
    except Exception:
        pass
    return out


def _entry_cost_sol(live_pos: Dict[str, Any]) -> float:
    """Remaining cost basis for an open live position (SOL)."""
    if live_pos.get("scaled_out"):
        rem = (live_pos.get("remaining_entry_spend") or {}).get("sol")
        if rem is not None:
            return float(rem)
        es = (live_pos.get("entry_spend") or {}).get("sol") or live_pos.get("spend_estimate")
        if es is not None:
            frac = float(live_pos.get("scale_out_frac") or 0.5)
            return float(es) * (1.0 - frac)
    es = (live_pos.get("entry_spend") or {}).get("sol") or live_pos.get("spend_estimate")
    return float(es or 0)


def write_wallet_cache() -> Dict[str, Any]:
    """RPC wallet snapshot for dashboard (admin container lacks requests/web3)."""
    cfg = load_config()
    live = load_live_book()
    monitor = load_monitor()
    bal = sizing_preview(cfg)

    sol_balance = float(bal.get("sol_balance") or 0)
    eth_balance = float(bal.get("eth_balance") or 0)
    sol_deployed = 0.0
    sol_mark = 0.0
    sol_scaled_back = 0.0
    sol_gross_entry = 0.0
    sol_positions: List[Dict[str, Any]] = []

    for pos in live.get("open") or []:
        if str(pos.get("chain")) != "solana":
            continue
        cost = _entry_cost_sol(pos)
        sol_deployed += cost
        es = (pos.get("entry_spend") or {}).get("sol") or pos.get("spend_estimate")
        if es is not None:
            sol_gross_entry += float(es)
        if pos.get("scaled_out"):
            sol_scaled_back += float((pos.get("partial_proceeds") or {}).get("sol") or 0)
        pos_mark = 0.0
        m = _live_roundtrip_mark(cfg, pos)
        if m:
            pos_mark = float(m.get("remainder_sol") or 0)
        sol_mark += pos_mark
        sol_positions.append({
            "symbol": pos.get("symbol"),
            "deployed_sol": round(cost, 6),
            "mark_sol": round(pos_mark, 6),
            "scaled": bool(pos.get("scaled_out")),
        })

    sol_equity = sol_balance + sol_mark
    doc: Dict[str, Any] = {
        "ts": iso(),
        "solana_scout": {
            "balance_sol": round(sol_balance, 6),
            "deployed_sol": round(sol_deployed, 6),
            "position_mark_sol": round(sol_mark, 6),
            "total_equity_sol": round(sol_equity, 6),
            "scaled_back_sol": round(sol_scaled_back, 6),
            "gross_entry_open_sol": round(sol_gross_entry, 6),
            "realized_pnl_sol": float(monitor.get("net_pnl_sol") or (live.get("stats") or {}).get("net_pnl_sol") or 0),
            "open_n": len(sol_positions),
            "open_positions": sol_positions,
        },
        "evm_base_scout": {
            "balance_eth": round(eth_balance, 6),
            "total_equity_eth": round(eth_balance, 6),
        },
    }
    save_json(WALLET_CACHE_PATH, doc)
    return doc


def _live_roundtrip_mark(cfg: Dict[str, Any], live_pos: Dict[str, Any]) -> Optional[Dict[str, float]]:
    """Executable round-trip mark via Jupiter (SOL) — value vs entry cost."""
    chain = str(live_pos.get("chain") or "")
    if chain != "solana":
        return None
    try:
        pubkey, _ = load_solana_keypair()
        token = str(live_pos.get("token"))
        balance = sol_token_balance_raw(pubkey, token)
        if balance <= 0:
            return None
        slip = int(cfg.get("slippage_bps") or 150)
        quote = jupiter_quote(token, SOL_MINT, balance, slip)
        remainder_sol = int(quote.get("outAmount") or 0) / 1e9
        entry_sol = _entry_lamports(live_pos) / 1e9
        if entry_sol <= 0:
            return None
        partial_sol = 0.0
        if live_pos.get("scaled_out"):
            partial_sol = float((live_pos.get("partial_proceeds") or {}).get("sol") or 0)
        total_value = partial_sol + remainder_sol
        unrealized_pct = (total_value - entry_sol) / entry_sol * 100.0
        return {
            "total_value_sol": total_value,
            "entry_sol": entry_sol,
            "remainder_sol": remainder_sol,
            "partial_sol": partial_sol,
            "unrealized_pct": unrealized_pct,
        }
    except Exception:
        return None


def _live_protective_exit_reason(
    cfg: Dict[str, Any],
    live_pos: Dict[str, Any],
    paper_pos: Dict[str, Any],
    mark: Optional[Dict[str, float]],
) -> Optional[str]:
    """Live-native exit while paper still open — divergence stop or stale take-profit."""
    if not mark:
        return None
    live_pct = float(mark["unrealized_pct"])

    if cfg.get("live_divergence_stop_enabled", True):
        thresh = float(cfg.get("live_divergence_stop_pct") or -12.0)
        if live_pct <= thresh:
            return "live_divergence_stop"

    if not cfg.get("live_stale_take_profit_enabled", True):
        return None

    paper_pct = float(paper_pos.get("unrealized_pct") or 0)
    min_live = float(cfg.get("live_stale_take_profit_min_live_pct") or 3.0)
    max_paper = float(cfg.get("live_stale_take_profit_max_paper_pct") or -2.0)
    min_gap = float(cfg.get("live_stale_take_profit_min_gap_pct") or 5.0)
    min_age = float(cfg.get("live_stale_take_profit_min_age_h") or 1.0)
    allowed_phases = set(cfg.get("live_stale_take_profit_phases") or ["MIXED", "SLOWING", "DRIP"])

    age_h = float(paper_pos.get("age_h") or 0)
    phase = str(paper_pos.get("phase") or "")
    vel = paper_pos.get("velocity") or {}
    m5 = float(vel.get("m5_pct") or 0)
    bs = float(vel.get("buy_sell_m5") or 999)
    gap = live_pct - paper_pct
    faucet_cooling = phase in allowed_phases or (m5 <= 0 and bs <= 1.2)

    if (
        paper_pct <= max_paper
        and live_pct >= min_live
        and gap >= min_gap
        and age_h >= min_age
        and faucet_cooling
    ):
        return "live_stale_take_profit"
    return None


def _close_live_position(
    cfg: Dict[str, Any],
    live: Dict[str, Any],
    lpos: Dict[str, Any],
    *,
    exit_reason: str,
    close_info: Optional[Dict[str, Any]],
    dry_run: bool,
) -> Dict[str, Any]:
    """Sell live leg and move to closed (paper may still be open for protective exits)."""
    pid = str(lpos.get("paper_id") or "")
    action: Dict[str, Any] = {
        "type": "sell",
        "paper_id": pid,
        "symbol": lpos.get("symbol"),
        "live_exit_reason": exit_reason,
    }
    if dry_run or not cfg.get("execute_swaps"):
        action["status"] = "dry_run"
        return action
    result = _execute_sell(cfg, lpos)
    tx_hash = result["tx_hash"]
    confirmed = False
    if str(lpos.get("chain")) == "solana":
        confirmed = sol_confirm_tx(tx_hash, timeout_s=60.0)
    action["status"] = "sent"
    action["tx_hash"] = tx_hash
    action["confirmed"] = confirmed
    pnl = result.get("pnl") or {}
    pnl_sol = pnl.get("sol") if isinstance(pnl, dict) else pnl
    if pnl_sol is not None:
        action["pnl_sol"] = pnl_sol
    lpos["closed_at"] = iso()
    lpos["exit_tx"] = tx_hash
    lpos["exit_reason"] = exit_reason
    lpos["pnl"] = pnl
    if exit_reason in ("live_divergence_stop", "live_stale_take_profit"):
        lpos["paper_still_open"] = True
    live.setdefault("closed", []).append(lpos)
    live["open"] = [p for p in (live.get("open") or []) if p.get("paper_id") != pid]
    stats = live.setdefault("stats", {"trades": 0, "wins": 0, "losses": 0, "net_pnl_sol": 0.0})
    stats["trades"] = int(stats.get("trades") or 0) + 1
    if pnl_sol is not None:
        stats["net_pnl_sol"] = round(float(stats.get("net_pnl_sol") or 0) + float(pnl_sol), 6)
        if float(pnl_sol) >= 0:
            stats["wins"] = int(stats.get("wins") or 0) + 1
        else:
            stats["losses"] = int(stats.get("losses") or 0) + 1
        if _should_halt_on_loss(cfg, float(pnl_sol), lpos, close_info):
            halt_live("loss_on_round_trip", pnl_sol=float(pnl_sol), symbol=str(lpos.get("symbol") or ""))
            action["halted"] = True
    append_lesson(
        f"LIVE SELL {lpos.get('symbol')} reason={exit_reason} paper={pid} tx={tx_hash}"
        + (f" pnl={float(pnl_sol):.4f} SOL" if pnl_sol is not None else "")
    )
    return action


def _find_paper_close(paper: Dict[str, Any], paper_id: str) -> Optional[Dict[str, Any]]:
    for c in reversed(paper.get("closed") or []):
        if str(c.get("id")) == paper_id:
            return c
    return None


def _roundtrip_pnl_lamports(live_pos: Dict[str, Any], final_proceeds: int) -> int:
    """Round-trip PnL including prior partial scale_out proceeds."""
    entry_lamports = _entry_lamports(live_pos)
    if live_pos.get("scaled_out"):
        partial_pnl = int((live_pos.get("partial_pnl") or {}).get("lamports") or 0)
        remaining_cost = int((live_pos.get("remaining_entry_spend") or {}).get("lamports") or 0)
        if remaining_cost <= 0 and entry_lamports > 0:
            frac = float(live_pos.get("scale_out_frac") or 0.5)
            remaining_cost = int(entry_lamports * (1.0 - frac))
        return partial_pnl + (final_proceeds - remaining_cost)
    return final_proceeds - entry_lamports


def _execute_scale_out(cfg: Dict[str, Any], live_pos: Dict[str, Any], frac: float) -> Dict[str, Any]:
    chain = str(live_pos.get("chain") or "")
    if chain == "solana":
        return _execute_scale_out_solana(cfg, live_pos, frac)
    if chain == "base":
        return _execute_scale_out_base(cfg, live_pos, frac)
    raise RuntimeError(f"unsupported chain: {chain}")


def _execute_scale_out_solana(cfg: Dict[str, Any], live_pos: Dict[str, Any], frac: float) -> Dict[str, Any]:
    pubkey, kp = load_solana_keypair()
    token = str(live_pos.get("token"))
    slip = int(cfg.get("slippage_bps") or 150)
    balance = sol_token_balance_raw(pubkey, token)
    if balance <= 0:
        raise RuntimeError("zero token balance to scale out")
    sell_amount = max(1, int(balance * frac))
    entry_lamports = _entry_lamports(live_pos)
    if entry_lamports <= 0:
        raise RuntimeError("scale_out requires entry_spend on live position")
    cost_portion = int(entry_lamports * frac)
    quote = jupiter_quote(token, SOL_MINT, sell_amount, slip)
    proceeds = int(quote.get("outAmount") or 0)
    tx_bytes = jupiter_swap_tx(quote, pubkey)
    tx_hash = send_solana_swap(kp, tx_bytes)
    pnl_lamports = proceeds - cost_portion
    remaining_cost = entry_lamports - cost_portion
    return {
        "tx_hash": tx_hash,
        "pnl": {"lamports": pnl_lamports, "sol": pnl_lamports / 1e9},
        "proceeds": {"lamports": proceeds, "sol": proceeds / 1e9},
        "remaining_entry_spend": {"lamports": remaining_cost, "sol": remaining_cost / 1e9},
    }


def _execute_scale_out_base(cfg: Dict[str, Any], live_pos: Dict[str, Any], frac: float) -> Dict[str, Any]:
    w3 = Web3(Web3.HTTPProvider(BASE_RPC))
    address, account = load_scout_account()
    token = Web3.to_checksum_address(str(live_pos.get("token")))
    balance = token_balance_raw(w3, token, address)
    if balance <= 0:
        raise RuntimeError("zero token balance to scale out")
    sell_amount = max(1, int(balance * frac))
    entry_wei = Web3.to_wei(float((live_pos.get("entry_spend") or {}).get("eth") or 0), "ether")
    cost_portion = int(entry_wei * frac)
    dec = token_decimals(w3, token)
    quote = paraswap_quote(token, NATIVE_ETH, sell_amount, dec, 18, "SELL", address)
    tx_data = paraswap_build_tx(quote, address, int(cfg.get("slippage_bps") or 150))
    bal_before = eth_balance_wei(w3, address)
    tx_hash = send_swap_tx(w3, account, tx_data)
    bal_after = eth_balance_wei(w3, address)
    proceeds = bal_after - bal_before
    pnl_wei = proceeds - cost_portion
    remaining_cost = int(entry_wei - cost_portion)
    return {
        "tx_hash": tx_hash,
        "pnl": {"eth": float(Web3.from_wei(pnl_wei, "ether"))},
        "proceeds": {"eth": float(Web3.from_wei(proceeds, "ether"))},
        "remaining_entry_spend": {"eth": float(Web3.from_wei(remaining_cost, "ether"))},
    }


def _execute_buy(cfg: Dict[str, Any], paper_pos: Dict[str, Any]) -> Dict[str, Any]:
    chain = str(paper_pos.get("chain") or "")
    if chain == "solana":
        return _execute_buy_solana(cfg, paper_pos)
    if chain == "base":
        return _execute_buy_base(cfg, paper_pos)
    raise RuntimeError(f"unsupported chain: {chain}")


def _execute_sell(cfg: Dict[str, Any], live_pos: Dict[str, Any]) -> Dict[str, Any]:
    chain = str(live_pos.get("chain") or "")
    if chain == "solana":
        return _execute_sell_solana(cfg, live_pos)
    if chain == "base":
        return _execute_sell_base(cfg, live_pos)
    raise RuntimeError(f"unsupported chain: {chain}")


def _execute_buy_base(cfg: Dict[str, Any], paper_pos: Dict[str, Any]) -> Dict[str, Any]:
    w3 = Web3(Web3.HTTPProvider(BASE_RPC))
    address, account = load_scout_account()
    if address.lower() != scout_address(cfg).lower():
        raise RuntimeError("scout address mismatch manifest vs keyfile")

    bal = eth_balance_wei(w3, address)
    spend = position_spend_wei(bal, cfg)
    if spend >= bal:
        raise RuntimeError("insufficient ETH after gas reserve")

    token = Web3.to_checksum_address(str(paper_pos.get("token")))
    quote = paraswap_quote(
        NATIVE_ETH,
        token,
        int(spend),
        18,
        token_decimals(w3, token),
        "SELL",
        address,
    )
    tx_data = paraswap_build_tx(quote, address, int(cfg.get("slippage_bps") or 150))
    tx_hash = send_swap_tx(w3, account, tx_data)
    return {"tx_hash": tx_hash, "entry_spend": {"eth": float(Web3.from_wei(spend, "ether"))}}


def _execute_sell_base(cfg: Dict[str, Any], live_pos: Dict[str, Any]) -> Dict[str, Any]:
    w3 = Web3(Web3.HTTPProvider(BASE_RPC))
    address, account = load_scout_account()
    bal_before = eth_balance_wei(w3, address)
    token = Web3.to_checksum_address(str(live_pos.get("token")))
    amount = token_balance_raw(w3, token, address)
    if amount <= 0:
        raise RuntimeError("zero token balance to sell")
    dec = token_decimals(w3, token)
    quote = paraswap_quote(
        token,
        NATIVE_ETH,
        amount,
        dec,
        18,
        "SELL",
        address,
    )
    tx_data = paraswap_build_tx(quote, address, int(cfg.get("slippage_bps") or 150))
    tx_hash = send_swap_tx(w3, account, tx_data)
    bal_after = eth_balance_wei(w3, address)
    entry_eth = (live_pos.get("entry_spend") or {}).get("eth")
    pnl_eth = float(Web3.from_wei(bal_after - bal_before, "ether"))
    pnl = {"eth": pnl_eth}
    if entry_eth is not None:
        pnl["eth_roundtrip"] = pnl_eth  # net wallet delta; gas included
    return {"tx_hash": tx_hash, "pnl": pnl}


def _execute_buy_solana(cfg: Dict[str, Any], paper_pos: Dict[str, Any]) -> Dict[str, Any]:
    pubkey, kp = load_solana_keypair()
    if pubkey != solana_scout_pubkey():
        raise RuntimeError("solana pubkey mismatch manifest vs keyfile")

    bal = sol_balance_lamports(pubkey)
    spend = position_spend_lamports(bal, cfg)

    token = str(paper_pos.get("token"))
    slip = int(cfg.get("slippage_bps") or 150)
    quote = jupiter_quote(SOL_MINT, token, spend, slip)
    tx_bytes = jupiter_swap_tx(quote, pubkey)
    tx_hash = send_solana_swap(kp, tx_bytes)
    return {
        "tx_hash": tx_hash,
        "entry_spend": {"lamports": spend, "sol": spend / 1e9},
    }


def _execute_sell_solana(cfg: Dict[str, Any], live_pos: Dict[str, Any]) -> Dict[str, Any]:
    pubkey, kp = load_solana_keypair()
    token = str(live_pos.get("token"))
    slip = int(cfg.get("slippage_bps") or 150)
    amount = sol_token_balance_raw(pubkey, token)
    if amount <= 0:
        raise RuntimeError("zero token balance to sell")
    quote = jupiter_quote(token, SOL_MINT, amount, slip)
    proceeds = int(quote.get("outAmount") or 0)
    tx_bytes = jupiter_swap_tx(quote, pubkey)
    tx_hash = send_solana_swap(kp, tx_bytes)
    pnl_lamports = _roundtrip_pnl_lamports(live_pos, proceeds)
    return {
        "tx_hash": tx_hash,
        "pnl": {"lamports": pnl_lamports, "sol": pnl_lamports / 1e9},
        "proceeds": {"lamports": proceeds, "sol": proceeds / 1e9},
    }
