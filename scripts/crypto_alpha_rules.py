#!/usr/bin/env python3
"""Single source of strategy thresholds. All hot-path scripts import this."""
from __future__ import annotations

import hashlib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, MutableMapping, Optional, Tuple

ROOT = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
POLICIES_DIR = ROOT / "strategy" / "policies"
ACTIVE_POLICY_PATH = ROOT / "strategy" / "active-policy.json"
CONTROL_PATH = ROOT / "control.json"

REQUIRED_KEYS = (
    "min_liq_usd",
    "early_abort_liq_usd",
    "time_stop_h",
    "take_profit_mult",
    "stop_loss_pct",
    "trail_activate_mult",
    "trail_giveback_pct",
    "allow_chains",
    "min_entry_score",
    "max_new_per_cycle",
    "scale_out_mult",
    "scale_out_frac",
    "early_scale_enabled",
    "early_scale_out_min",
    "early_scale_out_max",
    "early_scale_out_frac",
    "drip_exit_min_mult",
    "drip_exit_m5_pct_max",
    "drip_exit_buy_sell_max",
    "adapt_mode",
    "persistence_marks_required",
    "watchlist_ttl_min",
    "hard_entry_phases_allowed",
    "max_positions",
    "max_per_position_usdc",
    "max_watchlist_items",
    "max_pair_calls_per_mark",
    "http_timeout_s",
    "quote_failure_grace_marks",
    "shadow_candidate_limit",
    "llm_write_mode",
    "boost_score_mode",
    "shadow_boost_score_mode",
    "boost_score_cap",
    "rolling20_entry_throttle_enabled",
    "allow_auto_tune",
    "rolling20_entry_throttle_pnl",
    "position_policy_mode",
    "thesis_expired_enabled",
    "weak_cup_protect_enabled",
)

ADAPT_MODES = frozenset({"off", "log_only", "on"})
LLM_WRITE_MODES = frozenset({"proposals_only", "enabled"})
POSITION_POLICY_MODES = frozenset({"active", "entry_pinned"})

# Optional cycle-2 FAUCET_ON hard gate (T-CODE-039); synced into meme-book.rules when present.
FAUCET_GATE_KEYS = (
    "faucet_hard_gate_enabled",
    "faucet_entry_min_h1_pct",
    "faucet_entry_min_buy_sell_m5",
    "faucet_entry_min_pair_age_min",
)

# U-055: mid-cup scale (1.15–1.45× band) — optional in policy; synced when present.
MID_CUP_SCALE_KEYS = (
    "mid_cup_scale_enabled",
    "mid_cup_scale_min",
    "mid_cup_scale_max",
    "mid_cup_scale_frac",
    "trade_follow_hours",
    "max_follow_calls_per_mark",
)

_CACHE: Optional[Tuple["ActivePolicy", Tuple[float, float, int]]] = None


@dataclass(frozen=True)
class ActivePolicy:
    document: Dict[str, Any]
    rules: Dict[str, Any]
    policy_hash: str
    policy_id: str
    paper_cycle: int


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def policy_hash_of(document: Dict[str, Any]) -> str:
    return hashlib.sha256(_canonical_json(document).encode("utf-8")).hexdigest()


def policy_hash_short(document: Dict[str, Any], n: int = 12) -> str:
    return policy_hash_of(document)[:n]


def _assert_policy_file_safe(path: Path) -> None:
    if not path.is_file():
        raise ValueError(f"policy not a regular file: {path}")
    if path.is_symlink():
        raise ValueError(f"policy symlink rejected: {path}")
    try:
        resolved = path.resolve()
        policies_resolved = POLICIES_DIR.resolve()
        if policies_resolved not in resolved.parents and resolved != policies_resolved:
            raise ValueError(f"policy outside policies dir: {path}")
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"policy path resolution failed: {e}") from e
    mode = path.stat().st_mode
    if mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise ValueError(f"policy file group/world writable: {path}")


def _load_json(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError(f"expected JSON object: {path}")
    return data


def assert_rules_complete(rules: Dict[str, Any]) -> None:
    missing = [k for k in REQUIRED_KEYS if k not in rules]
    if missing:
        raise ValueError(f"active policy missing rule keys: {missing}")
    if rules.get("adapt_mode") not in ADAPT_MODES:
        raise ValueError(f"invalid adapt_mode: {rules.get('adapt_mode')}")
    if rules.get("llm_write_mode") not in LLM_WRITE_MODES:
        raise ValueError(f"invalid llm_write_mode: {rules.get('llm_write_mode')}")
    if rules.get("position_policy_mode") not in POSITION_POLICY_MODES:
        raise ValueError(f"invalid position_policy_mode: {rules.get('position_policy_mode')}")
    if rules.get("thesis_expired_enabled") and rules.get("weak_cup_protect_enabled"):
        raise ValueError("thesis_expired_enabled and weak_cup_protect_enabled cannot both be true")
    es_min = float(rules["early_scale_out_min"])
    es_max = float(rules["early_scale_out_max"])
    scale_mult = float(rules["scale_out_mult"])
    if not (es_min < es_max <= scale_mult):
        raise ValueError("early scale band must satisfy min < max <= scale_out_mult")
    for frac_key in ("scale_out_frac", "early_scale_out_frac"):
        frac = float(rules[frac_key])
        if not (0 < frac <= 1):
            raise ValueError(f"{frac_key} must be in (0,1]")
    if rules.get("mid_cup_scale_enabled", False):
        mc_min = float(rules.get("mid_cup_scale_min", es_max))
        mc_frac = float(rules.get("mid_cup_scale_frac", 0.5))
        if mc_min < es_max:
            raise ValueError("mid_cup_scale_min must be >= early_scale_out_max")
        if not (0 < mc_frac <= 1):
            raise ValueError("mid_cup_scale_frac must be in (0,1]")


def pin_entry_size(pos: MutableMapping[str, Any]) -> float:
    """Original entry notional — scale tiers are % of this, capped by remaining."""
    if pos.get("entry_size_usdc") is None:
        pos["entry_size_usdc"] = float(pos.get("size_usdc") or 0)
    return float(pos["entry_size_usdc"] or 0)


def scale_slice_usdc(pos: MutableMapping[str, Any], frac_of_entry: float) -> float:
    """USDC to scale out: frac_of_entry × original size, capped by remaining."""
    orig = pin_entry_size(pos)
    remaining = float(pos.get("size_usdc") or 0)
    return min(round(orig * float(frac_of_entry), 2), remaining)


def can_partial_scale(remaining: float, take: float, *, min_remainder: float = 5.0) -> bool:
    """Allow scale slice if meaningful; may take entire remainder (A50+B50 path)."""
    if take < min_remainder or take > remaining:
        return False
    if take >= remaining:
        return True
    return (remaining - take) >= min_remainder


def _parse_policy_document(document: Dict[str, Any], expected_hash: Optional[str] = None) -> ActivePolicy:
    for key in ("schema_version", "policy_id", "paper_cycle", "rules"):
        if key not in document:
            raise ValueError(f"policy missing top-level {key}")
    h = policy_hash_of(document)
    if expected_hash and h != expected_hash:
        raise ValueError(f"policy hash mismatch expected={expected_hash} got={h}")
    rules = document["rules"]
    if not isinstance(rules, dict):
        raise ValueError("policy rules must be object")
    assert_rules_complete(rules)
    return ActivePolicy(
        document=document,
        rules=rules,
        policy_hash=h,
        policy_id=str(document["policy_id"]),
        paper_cycle=int(document["paper_cycle"]),
    )


def load_policy_by_hash(policy_hash: str) -> ActivePolicy:
    if len(policy_hash) not in (12, 64):
        raise ValueError("policy_hash must be 12 or 64 hex chars")
    candidates = list(POLICIES_DIR.glob("*.json"))
    for path in candidates:
        _assert_policy_file_safe(path)
        doc = _load_json(path)
        h = policy_hash_of(doc)
        if h == policy_hash or h.startswith(policy_hash):
            return _parse_policy_document(doc, expected_hash=h)
    raise FileNotFoundError(f"no policy matching hash {policy_hash}")


def load_active_policy(force: bool = False) -> ActivePolicy:
    global _CACHE
    if not ACTIVE_POLICY_PATH.exists():
        raise FileNotFoundError(f"missing active policy pointer: {ACTIVE_POLICY_PATH}")
    ptr_mtime = ACTIVE_POLICY_PATH.stat().st_mtime
    ptr = _load_json(ACTIVE_POLICY_PATH)
    rel = ptr.get("relative_path")
    expected = ptr.get("expected_sha256")
    if not rel or not expected:
        raise ValueError("active-policy.json missing relative_path or expected_sha256")
    if ".." in str(rel) or str(rel).startswith("/"):
        raise ValueError("active policy relative_path must be under strategy/policies")
    target = (ROOT / "strategy" / rel).resolve()
    _assert_policy_file_safe(target)
    st = target.stat()
    cache_key = (ptr_mtime, st.st_mtime, st.st_size)
    if not force and _CACHE and _CACHE[1] == cache_key:
        return _CACHE[0]
    doc = _load_json(target)
    policy = _parse_policy_document(doc, expected_hash=str(expected))
    _CACHE = (policy, cache_key)
    return policy


def load_control() -> Dict[str, Any]:
    if not CONTROL_PATH.exists():
        return {
            "schema_version": "1.0",
            "entries_enabled": False,
            "maintenance_mode": False,
            "reason": "missing_control_defaults_disabled",
            "updated_at": "",
            "updated_by": "system",
        }
    try:
        c = _load_json(CONTROL_PATH)
    except Exception:
        return {
            "schema_version": "1.0",
            "entries_enabled": False,
            "maintenance_mode": True,
            "reason": "malformed_control",
            "updated_at": "",
            "updated_by": "system",
        }
    return c


# U-050 / U-051 / U-054: cycle-3 P0 entry gates (boost_faucet FAUCET_ON prey filter).
U050_MAX_PAIR_AGE_MIN = 5760.0  # 4d — HOWL ~7024m tuition (was 7d; 7024m slipped through)
U051_MAX_SCORE = 10.0
U051_MAX_BOOST = 30.0
U054_AGED_PAIR_MIN = 2880.0  # 2d — aged + min-boost weak_faucet prey ($HOWL H-MEME-151)
U054_MAX_SCORE = 10.5  # barely-passing score on stale pairs
# U-049 / H-MEME-157: mid-aged parabolic FAUCET prey (CatWifAura 81m h1 48% stop -10.44)
U049_PARABOLIC_MIN_AGE_MIN = 60.0
U049_PARABOLIC_MAX_AGE_MIN = U054_AGED_PAIR_MIN
U049_PARABOLIC_H1_PCT = 45.0
U049_PARABOLIC_M5_PCT = 30.0


def faucet_hard_gate_veto(vel: Optional[Mapping[str, Any]], rules: Mapping[str, Any]) -> Optional[str]:
    """Block FAUCET_ON boost_faucet when refill/chase prey signals present (cycle-2 sample-backed)."""
    if not rules.get("faucet_hard_gate_enabled"):
        return None
    if not vel:
        return "FAUCET_GATE_NO_VEL"
    if str(vel.get("phase") or "") != "FAUCET_ON":
        return None
    min_h1 = float(rules.get("faucet_entry_min_h1_pct") if rules.get("faucet_entry_min_h1_pct") is not None else 0.0)
    min_bs = float(rules.get("faucet_entry_min_buy_sell_m5") or 1.45)
    min_age = float(rules.get("faucet_entry_min_pair_age_min") or 15.0)
    h1 = float(vel.get("h1_pct") or 0)
    bs = float(vel.get("buy_sell_m5") or 0)
    age = float(vel.get("pair_age_min") or 0)
    if h1 <= min_h1:
        return f"FAUCET_GATE_H1<={min_h1}"
    if bs < min_bs:
        return f"FAUCET_GATE_BS<{min_bs}"
    if age < min_age:
        return f"FAUCET_GATE_AGE<{min_age}"
    return None


def faucet_entry_quality_veto(
    vel: Optional[Mapping[str, Any]],
    *,
    entry_score: float,
    boost_amount: Any,
    entry_pattern: str = "boost_faucet",
) -> Optional[str]:
    """U-050/U-051: reject marginal or ancient FAUCET_ON boost_faucet entries."""
    if str(entry_pattern or "") != "boost_faucet":
        return None
    phase = str((vel or {}).get("phase") or "")
    if phase != "FAUCET_ON":
        return None
    age = float((vel or {}).get("pair_age_min") or 0)
    if age > U050_MAX_PAIR_AGE_MIN:
        return f"U-050 pair_age={age:.0f}m>{U050_MAX_PAIR_AGE_MIN:.0f}m"
    try:
        boost = float(boost_amount) if boost_amount is not None else None
    except (TypeError, ValueError):
        boost = None
    if float(entry_score) < U051_MAX_SCORE and boost is not None and boost <= U051_MAX_BOOST:
        return f"U-051 score={float(entry_score):.3f}<{U051_MAX_SCORE} boost={boost:.0f}<={U051_MAX_BOOST:.0f}"
    # U-054: aged pair + floor boost + marginal score → weak_faucet prey (HOWL −7.29 @ cycle-3)
    if (
        age > U054_AGED_PAIR_MIN
        and boost is not None
        and boost <= U051_MAX_BOOST
        and float(entry_score) <= U054_MAX_SCORE
    ):
        return (
            f"U-054 aged={age:.0f}m>{U054_AGED_PAIR_MIN:.0f}m "
            f"boost={boost:.0f}<={U051_MAX_BOOST:.0f} score={float(entry_score):.3f}<={U054_MAX_SCORE}"
        )
    # U-049: parabolic h1/m5 on mid-aged FAUCET (T-CODE-009 gap at age 60–2880m)
    h1 = float((vel or {}).get("h1_pct") or 0)
    m5 = float((vel or {}).get("m5_pct") or 0)
    if U049_PARABOLIC_MIN_AGE_MIN <= age < U049_PARABOLIC_MAX_AGE_MIN:
        if h1 > U049_PARABOLIC_H1_PCT:
            return f"U-049 parabolic_h1={h1:.1f}>{U049_PARABOLIC_H1_PCT} age={age:.0f}m"
        if m5 > U049_PARABOLIC_M5_PCT:
            return f"U-049 parabolic_m5={m5:.1f}>{U049_PARABOLIC_M5_PCT} age={age:.0f}m"
    return None


def cycle_new_opens(book: Mapping[str, Any]) -> int:
    """Opens in current 48h paper cycle (U-050 bundle: true max_new_per_cycle)."""
    if "cycle_new_opens" in book:
        return int(book.get("cycle_new_opens") or 0)
    return 0


def ensure_cycle_open_counter(book: MutableMapping[str, Any]) -> None:
    """Initialize cycle_new_opens after deploy; 0 = resume trading post H-MEME-141 fix."""
    if "cycle_new_opens" not in book:
        book["cycle_new_opens"] = 0


def record_cycle_open(book: MutableMapping[str, Any]) -> None:
    """Increment 48h-cycle open counter after a successful meme entry."""
    ensure_cycle_open_counter(book)
    book["cycle_new_opens"] = int(book.get("cycle_new_opens") or 0) + 1


def paper_cycle_can_open(book: Mapping[str, Any], rules: Mapping[str, Any]) -> Tuple[bool, str]:
    """Enforce max_new_per_cycle as one open per 48h paper cycle."""
    max_new = int(rules.get("max_new_per_cycle") or 1)
    n = cycle_new_opens(book)
    if n >= max_new:
        return False, f"max_new_per_cycle {n}>={max_new}"
    return True, "ok"


def sync_book_rules_from_policy(book: Dict[str, Any], rules: Mapping[str, Any]) -> None:
    """Pin hot-path thresholds from active policy; book keeps adapt metadata (rolling_20, tune_note, …)."""
    br = book.setdefault("rules", {})
    for key in REQUIRED_KEYS:
        if key in rules:
            br[key] = rules[key]
    for key in FAUCET_GATE_KEYS:
        if key in rules:
            br[key] = rules[key]
    for key in MID_CUP_SCALE_KEYS:
        if key in rules:
            br[key] = rules[key]


def entries_enabled() -> Tuple[bool, str]:
    c = load_control()
    if c.get("maintenance_mode"):
        return False, "maintenance_mode"
    if not c.get("entries_enabled", False):
        return False, str(c.get("reason") or "entries_disabled")
    return True, "ok"


def llm_write_mode() -> str:
    try:
        policy = load_active_policy()
        return str(policy.rules.get("llm_write_mode") or "proposals_only")
    except Exception:
        return "proposals_only"
