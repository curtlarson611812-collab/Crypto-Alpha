#!/usr/bin/env python3
"""Single source of strategy thresholds. All hot-path scripts import this."""
from __future__ import annotations

import hashlib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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
