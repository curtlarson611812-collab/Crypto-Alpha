#!/usr/bin/env python3
"""Archive paper cycle N and start cycle N+1 with fresh books (warm memory retained).

Owner policy (2026-07-22): at ~48h paper runtime, reset arb + meme books and run
another 48h observation window using code gates + warm lessons — do NOT auto-fund live.

Cycle-2+: materialize immutable policy from template + cycle-1 frozen exit rules.

  python3 crypto-alpha-paper-reset.py --dry-run
  python3 crypto-alpha-paper-reset.py --reason cycle_1_complete
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import crypto_alpha_io as caio
import crypto_alpha_pilots as pilots_mod
import crypto_alpha_rules as rules_mod

ROOT = Path(os.environ.get("MT_ALPHA_ROOT", "/data/state/knowledge/crypto-alpha"))
PAPER = ROOT / "paper"
MANIFEST = PAPER / "cycle-manifest.json"
MEME_BOOK = PAPER / "meme-book.json"
LESSONS = ROOT / "lessons.jsonl"
ARB_CFG = Path(os.environ.get("MT_ARB_CFG", "/data/state/treasury/arb-paper-config.json"))
TEMPLATE_PATH = ROOT / "strategy" / "templates" / "cycle2-entry-v1.template.json"
ACTIVE_POLICY_PATH = ROOT / "strategy" / "active-policy.json"
POLICIES_DIR = ROOT / "strategy" / "policies"
RESET_LOCK = caio.locks_dir(ROOT) / "paper-reset.lock"

# Exit thresholds frozen from cycle-1 (book + active policy); entry comes from template.
EXIT_RULE_KEYS: Tuple[str, ...] = (
    "early_abort_liq_usd",
    "time_stop_h",
    "take_profit_mult",
    "stop_loss_pct",
    "trail_activate_mult",
    "trail_giveback_pct",
    "scale_out_mult",
    "scale_out_frac",
    "early_scale_enabled",
    "early_scale_out_min",
    "early_scale_out_max",
    "early_scale_out_frac",
    "drip_exit_min_mult",
    "drip_exit_m5_pct_max",
    "drip_exit_buy_sell_max",
    "position_policy_mode",
    "thesis_expired_enabled",
    "weak_cup_protect_enabled",
)

# Book-only metadata not validated by assert_rules_complete (carried into meme-book.rules).
CYCLE2_BOOK_EXTRAS: Dict[str, Any] = {
    "entry_mandate": "P0 owner focus — reject prey entries over tuning exits",
    "learned_focus": [
        "ENTRY: FAUCET_ON phase at open",
        "ENTRY: no naked boost_scored / boost_faucet without scale path",
        "EXIT: boost_scored+drip / boost_faucet+drip / scale+drip (proven cycle 1)",
    ],
    "entry_playbook": "playbooks/ENTRY-ROUND2.md",
}

CYCLE2_STATE_FILES: Dict[str, Path] = {
    "watchlist": PAPER / "watchlist.json",
    "engine_state": PAPER / "engine-state.json",
    "entry_journal": PAPER / "entry-journal.json",
    "candidate_decisions": PAPER / "candidate-decisions.jsonl",
}


def iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text())


def save_json(path: Path, obj: Any) -> None:
    caio.atomic_write_json(path, obj)


def load_manifest() -> Dict[str, Any]:
    if MANIFEST.exists():
        return load_json(MANIFEST)
    return {
        "schema_version": "1.0",
        "policy": "reset_at_48h",
        "current_cycle": 1,
        "cycle_started_at": "2026-07-22T01:45:00+00:00",
        "target_reset_at": "2026-07-24T01:45:00+00:00",
        "promote_to_ready_for_fund": False,
        "archives": [],
    }


def _merge_frozen_exit_rules(book_rules: Dict[str, Any], policy_rules: Dict[str, Any]) -> Dict[str, Any]:
    """Prefer meme-book exit values, then active policy (cycle-1 truth)."""
    frozen: Dict[str, Any] = {}
    for key in EXIT_RULE_KEYS:
        if key in book_rules:
            frozen[key] = book_rules[key]
        elif key in policy_rules:
            frozen[key] = policy_rules[key]
        else:
            raise ValueError(f"missing exit rule key for materialization: {key}")
    return frozen


def materialize_cycle2_policy(
    *,
    paper_cycle: int,
    meme_book: Dict[str, Any],
    template_path: Optional[Path] = None,
) -> Tuple[Dict[str, Any], str, str]:
    """Build immutable cycle-2 policy: template entry overrides + frozen cycle-1 exits."""
    tpl_path = template_path or TEMPLATE_PATH
    if not tpl_path.is_file():
        raise FileNotFoundError(f"missing cycle2 template: {tpl_path}")
    template = load_json(tpl_path)
    if not isinstance(template, dict):
        raise ValueError(f"template must be object: {tpl_path}")
    overrides = template.get("overrides")
    if not isinstance(overrides, dict):
        raise ValueError(f"template missing overrides object: {tpl_path}")

    active = rules_mod.load_active_policy(force=True)
    book_rules = meme_book.get("rules") if isinstance(meme_book.get("rules"), dict) else {}
    frozen_exits = _merge_frozen_exit_rules(book_rules, active.rules)

    rules: Dict[str, Any] = dict(overrides)
    rules.update(frozen_exits)
    rules["paper_cycle"] = paper_cycle
    rules["adapt_loops"] = 0
    rules["rolling_20_pnl"] = 0.0
    rules["rolling_20_wr"] = 0.0
    rules.setdefault("online_adapt", True)
    for key, val in CYCLE2_BOOK_EXTRAS.items():
        rules.setdefault(key, val)

    document: Dict[str, Any] = {
        "schema_version": str(template.get("schema_version") or "2.0.0"),
        "policy_id": str(template.get("policy_id") or "CYCLE2_ENTRY_FOCUS"),
        "paper_cycle": paper_cycle,
        "rules": rules,
    }
    rules_mod.assert_rules_complete(rules)
    full_hash = rules_mod.policy_hash_of(document)
    short_hash = rules_mod.policy_hash_short(document, 12)
    return document, full_hash, short_hash


def policy_artifact_path(hash12: str) -> Path:
    return POLICIES_DIR / f"cycle2-entry-v1-{hash12}.json"


def activate_materialized_policy(
    document: Dict[str, Any],
    full_hash: str,
    hash12: str,
    reason: str,
    dry_run: bool,
) -> Path:
    """Write policy file (real reset) and atomically repoint active-policy.json."""
    path = policy_artifact_path(hash12)
    rel = f"policies/cycle2-entry-v1-{hash12}.json"
    ptr = {
        "schema_version": "1.0",
        "relative_path": rel,
        "expected_sha256": full_hash,
        "activated_at": iso(),
        "activation_event_id": f"paper-reset-{uuid.uuid4().hex[:12]}",
        "reason": reason,
    }
    if dry_run:
        return path

    def _write() -> None:
        caio.atomic_write_json(path, document)
        caio.atomic_write_json(ACTIVE_POLICY_PATH, ptr)
        # Policy safety check rejects group/world-writable files (umask 002 → 664).
        os.chmod(path, 0o644)
        os.chmod(ACTIVE_POLICY_PATH, 0o644)

    caio.with_file_lock(RESET_LOCK, _write, timeout_s=30.0)
    return path


def summarize_meme(book: Dict[str, Any]) -> Dict[str, Any]:
    cash = float(book.get("cash_usdc") or 0)
    open_n = len(book.get("open") or [])
    marked = sum(
        float(p.get("size_usdc") or 0) * float(p.get("mult") or 1.0)
        for p in (book.get("open") or [])
    )
    st = book.get("stats") or {}
    return {
        "cash_usdc": round(cash, 4),
        "open_n": open_n,
        "marked_open_usdc": round(marked, 4),
        "equity_approx_usdc": round(cash + marked, 4),
        "closed_trades": int(st.get("trades") or 0),
        "net_pnl_usdc": float(st.get("net_pnl_usdc") or 0),
        "started_at": book.get("started_at"),
    }


def summarize_arb(state: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "equity_usdc": float(state.get("equity_usdc") or 0),
        "net_pnl_usdc": float(state.get("net_pnl_usdc") or 0),
        "trades": int(state.get("trades") or 0),
        "started_at": state.get("started_at"),
        "runtime_h": state.get("runtime_h"),
    }


def fresh_arb_state(paper_equity: float) -> Dict[str, Any]:
    return {
        "started_at": iso(),
        "mode": "PAPER",
        "equity_usdc": paper_equity,
        "cash_usdc": paper_equity,
        "peak_equity": paper_equity,
        "trades": 0,
        "wins": 0,
        "losses": 0,
        "gross_pnl_usdc": 0.0,
        "net_pnl_usdc": 0.0,
        "fees_paid_usdc": 0.0,
        "max_drawdown_pct": 0.0,
        "opportunities_seen": 0,
        "last_prices": {},
        "paper_cycle": None,  # filled by caller
    }


def fresh_meme_book(cycle: int, rules: Dict[str, Any], paper_equity: float = 500.0) -> Dict[str, Any]:
    book_rules = dict(rules)
    book_rules["paper_cycle"] = cycle
    max_pos = int(book_rules.get("max_positions") or 5)
    max_per = float(book_rules.get("max_per_position_usdc") or 50.0)
    return {
        "schema_version": "1.0",
        "started_at": iso(),
        "paper_equity_usdc": paper_equity,
        "cash_usdc": paper_equity,
        "max_positions": max_pos,
        "max_per_position_usdc": max_per,
        "cycle_new_opens": 0,
        "rules": book_rules,
        "open": [],
        "closed": [],
        "stats": {"trades": 0, "wins": 0, "losses": 0, "net_pnl_usdc": 0.0},
    }


def resolve_target_reset_at(cfg: Dict[str, Any], manifest: Dict[str, Any]) -> Optional[str]:
    """Prefer manifest; fall back to arb config (U-052)."""
    return manifest.get("target_reset_at") or (cfg.get("paper_cycle") or {}).get("target_reset_at") or (
        cfg.get("paper_cycle") or {}
    ).get("target_reset_utc")


def sync_arb_config_cycle_target(cfg: Dict[str, Any], manifest: Dict[str, Any]) -> bool:
    """U-052: Keep arb-paper-config paper_cycle target aligned with cycle-manifest."""
    target = manifest.get("target_reset_at")
    if not target:
        return False
    pc = cfg.setdefault("paper_cycle", {})
    old = pc.get("target_reset_at") or pc.get("target_reset_utc")
    changed = old != target
    pc["target_reset_at"] = target
    pc.pop("target_reset_utc", None)
    if manifest.get("current_cycle") is not None:
        pc["current_cycle"] = manifest["current_cycle"]
    if manifest.get("cycle_started_at"):
        pc["cycle_started_at"] = manifest["cycle_started_at"]
    return changed


def cycle_runtime_h(started_at: Optional[str]) -> Optional[float]:
    if not started_at:
        return None
    try:
        dt = datetime.fromisoformat(str(started_at).replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0
    except Exception:
        return None


def clear_cycle2_runtime_state(archive_dir: Path, dry_run: bool) -> Dict[str, List[str]]:
    """Reset watchlist / engine-state / journals; archive candidate-decisions first."""
    cleared: List[str] = []
    archived: List[str] = []
    for name, path in CYCLE2_STATE_FILES.items():
        if not path.exists():
            continue
        cleared.append(str(path))
        if dry_run:
            continue
        if name == "candidate_decisions":
            archive_dir.mkdir(parents=True, exist_ok=True)
            dest = archive_dir / path.name
            shutil.copy2(path, dest)
            archived.append(str(dest))
            path.write_text("")
            continue
        if path.suffix == ".jsonl":
            path.write_text("")
        elif name == "entry_journal":
            caio.atomic_write_json(path, {"schema_version": "1.0", "records": []})
        else:
            empty: Dict[str, Any] = {
                "schema_version": "1.0",
                "cleared_at": iso(),
                "items": [],
            }
            if name == "engine_state":
                empty["cursor"] = {}
            caio.atomic_write_json(path, empty)
    return {"cleared": cleared, "archived": archived}


def archive_cycle(
    cycle: int,
    meme_summary: Dict[str, Any],
    arb_summary: Dict[str, Any],
    dry_run: bool,
) -> Path:
    tag = f"cycle-{cycle}-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    dest = PAPER / "archives" / tag
    if dry_run:
        return dest
    dest.mkdir(parents=True, exist_ok=True)
    for src in [
        MEME_BOOK,
        PAPER / "mark-history.jsonl",
        PAPER / "adapt-log.jsonl",
    ]:
        if src.exists():
            shutil.copy2(src, dest / src.name)
    cfg = load_json(ARB_CFG)
    paths = cfg.get("paths") or {}
    for key in ("state", "ledger", "opportunities", "latest"):
        p = paths.get(key)
        if p and Path(p).exists():
            shutil.copy2(Path(p), dest / Path(p).name)
    save_json(
        dest / "cycle-summary.json",
        {
            "ts": iso(),
            "cycle": cycle,
            "meme": meme_summary,
            "arb": arb_summary,
            "policy": "reset_at_48h_owner_2026-07-22",
        },
    )
    return dest


def append_lesson(summary: str, cycle: int, archive: str) -> None:
    row = {
        "ts": iso(),
        "kind": "paper_cycle_reset",
        "summary": summary,
        "pattern": "multi",
        "paper_cycle": cycle,
        "archive": archive,
    }
    LESSONS.parent.mkdir(parents=True, exist_ok=True)
    with LESSONS.open("a") as f:
        f.write(json.dumps(row) + "\n")


def flatten_meme_opens(book: Dict[str, Any]) -> int:
    """Force-close all open meme positions at last mark for cycle archive."""
    n = 0
    still: list = []
    for pos in book.get("open") or []:
        px = pos.get("mark_px") or pos.get("entry_px")
        entry = float(pos.get("entry_px") or 0)
        use_size = float(pos.get("size_usdc") or 0)
        pnl = 0.0
        if px and entry > 0:
            pnl = use_size * (float(px) / entry - 1.0)
        book["cash_usdc"] = float(book.get("cash_usdc") or 0) + use_size + pnl
        closed = {
            **pos,
            "closed_at": iso(),
            "exit_px": px,
            "exit_reason": "paper_cycle_reset",
            "pnl_usdc": round(pnl, 4),
        }
        book.setdefault("closed", []).append(closed)
        st = book.setdefault("stats", {})
        st["trades"] = int(st.get("trades") or 0) + 1
        if pnl >= 0:
            st["wins"] = int(st.get("wins") or 0) + 1
        else:
            st["losses"] = int(st.get("losses") or 0) + 1
        st["net_pnl_usdc"] = round(float(st.get("net_pnl_usdc") or 0) + pnl, 4)
        n += 1
    book["open"] = still
    if n:
        save_json(MEME_BOOK, book)
    return n


def run_reset(reason: str, dry_run: bool, force: bool) -> Dict[str, Any]:
    manifest = load_manifest()
    cycle = int(manifest.get("current_cycle") or 1)
    cfg = load_json(ARB_CFG)
    paths = cfg.get("paths") or {}
    state_path = Path(paths["state"])
    arb_state = load_json(state_path) if state_path.exists() else {}
    meme_book = load_json(MEME_BOOK) if MEME_BOOK.exists() else {}

    # U-053: guard runtime before any flatten — spurious reset must not close opens.
    started = arb_state.get("started_at") or manifest.get("cycle_started_at")
    runtime_h = cycle_runtime_h(str(started) if started else None)
    min_runtime = float(cfg.get("proven_gate", {}).get("min_runtime_h", 48))
    if runtime_h is not None and not force and not dry_run:
        if runtime_h < min_runtime - 0.5:
            return {
                "ok": False,
                "error": "runtime_below_48h",
                "runtime_h": round(runtime_h, 2),
                "hint": "use --force if owner explicitly resets early",
            }

    flattened = 0
    if (meme_book.get("open") or []) and not dry_run:
        flattened = flatten_meme_opens(meme_book)
        meme_book = load_json(MEME_BOOK)

    meme_summary = summarize_meme(meme_book)
    arb_summary = summarize_arb(arb_state)
    if runtime_h is not None:
        arb_summary["runtime_h"] = round(runtime_h, 2)

    open_n = meme_summary["open_n"]
    if open_n and not force and not dry_run:
        return {
            "ok": False,
            "error": "meme_open_positions",
            "open_n": open_n,
            "hint": "flatten failed; use --force",
        }

    next_cycle = cycle + 1
    try:
        policy_doc, policy_hash, policy_hash12 = materialize_cycle2_policy(
            paper_cycle=next_cycle,
            meme_book=meme_book,
        )
    except Exception as exc:
        return {"ok": False, "error": "policy_materialization_failed", "detail": str(exc)}

    policy_path = policy_artifact_path(policy_hash12)

    archive_path = archive_cycle(cycle, meme_summary, arb_summary, dry_run)
    paper_equity_arb = float(cfg.get("paper_equity_usdc") or 2000.0)
    paper_equity_meme = float(meme_book.get("paper_equity_usdc") or 500.0)

    result: Dict[str, Any] = {
        "ok": True,
        "dry_run": dry_run,
        "reason": reason,
        "from_cycle": cycle,
        "to_cycle": next_cycle,
        "archive": str(archive_path),
        "meme_before": meme_summary,
        "arb_before": arb_summary,
        "meme_flattened": flattened,
        "policy_path": str(policy_path),
        "policy_hash": policy_hash,
        "policy_hash12": policy_hash12,
        "policy_id": policy_doc.get("policy_id"),
        "frozen_exit_keys": list(EXIT_RULE_KEYS),
    }

    if dry_run:
        return result

    activated_path = activate_materialized_policy(
        policy_doc, policy_hash, policy_hash12, reason, dry_run=False
    )
    result["policy_path"] = str(activated_path)

    new_meme = fresh_meme_book(next_cycle, policy_doc["rules"], paper_equity_meme)
    new_meme["pilot_id"] = "A"
    new_meme["pilot_slug"] = "control"
    new_meme["pilot_label"] = "Control K3/15"
    save_json(MEME_BOOK, new_meme)
    parallel = pilots_mod.reset_parallel_pilots(
        cycle=next_cycle,
        base_rules=policy_doc["rules"],
        paper_equity=paper_equity_meme,
    )
    result["parallel_pilots"] = parallel
    pilots_mod.save_manifest(
        {
            "schema_version": "1.0",
            "started_at": iso(),
            "paper_equity_usdc": paper_equity_meme,
            "pilots": pilots_mod.PILOT_SPECS,
            "notes": "Phase 1 parallel paper — reset with cycle",
        }
    )
    new_arb = fresh_arb_state(paper_equity_arb)
    new_arb["paper_cycle"] = next_cycle
    save_json(state_path, new_arb)

    cfg["mode"] = "PAPER"
    cfg.setdefault("paper_cycle", {})
    pc = cfg["paper_cycle"]
    pc.update(
        {
            "policy": manifest.get("policy", "reset_at_48h"),
            "current_cycle": next_cycle,
            "cycle_started_at": new_arb["started_at"],
            "promote_to_ready_for_fund": False,
            "last_reset_at": iso(),
            "last_reset_reason": reason,
            "active_policy_hash": policy_hash,
        }
    )

    manifest["current_cycle"] = next_cycle
    manifest["cycle_started_at"] = new_arb["started_at"]
    manifest["last_archive"] = str(archive_path)
    manifest["archives"] = (manifest.get("archives") or []) + [
        {"cycle": cycle, "path": str(archive_path), "ts": iso()}
    ]
    started_dt = datetime.fromisoformat(new_arb["started_at"].replace("Z", "+00:00"))
    manifest["target_reset_at"] = (
        started_dt + timedelta(hours=float(cfg.get("proven_gate", {}).get("min_runtime_h", 48)))
    ).isoformat()
    if next_cycle == 2:
        manifest["round2_entry_focus"] = manifest.get("round2_entry_focus") or {}
        manifest["experiment_id"] = "CYCLE2_CONFIRMED_FAUCET_V1"
        manifest["cycle2_experiment"] = {
            "experiment_id": "CYCLE2_CONFIRMED_FAUCET_V1",
            "started_at": new_arb["started_at"],
            "baseline_archive": str(archive_path),
            "active_policy_sha256": policy_hash,
            "primary_lever": "FAUCET_ONLY_K3_PERSISTENCE",
            "frozen": ["exit_thresholds", "flat_position_size", "boost_decision_score", "auto_tune"],
            "minimum_full_closes": 30,
            "target_review_hours": [24, 48],
            "auto_reset_authorized": False,
        }
    save_json(MANIFEST, manifest)
    # U-052: mirror target into arb config so reset_due() does not fire early.
    sync_arb_config_cycle_target(cfg, manifest)
    save_json(ARB_CFG, cfg)

    state_clear = clear_cycle2_runtime_state(archive_path, dry_run=False)
    result["cleared_state"] = state_clear

    summary = (
        f"Paper cycle {cycle}→{next_cycle} reset ({reason}): "
        f"meme equity~{meme_summary['equity_approx_usdc']} net {meme_summary['net_pnl_usdc']:.2f}; "
        f"arb equity {arb_summary['equity_usdc']:.2f} net {arb_summary['net_pnl_usdc']:.2f}; "
        f"archive {archive_path.name}; policy {policy_hash12}"
    )
    append_lesson(summary, next_cycle, str(archive_path))
    result["summary"] = summary
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="Reset crypto-alpha paper books for next 48h cycle")
    ap.add_argument("--dry-run", action="store_true", help="Summarize only; no writes")
    ap.add_argument("--force", action="store_true", help="Skip 48h / open-position guards")
    ap.add_argument("--reason", default="scheduled_48h", help="Audit reason string")
    ap.add_argument(
        "--sync-target",
        action="store_true",
        help="U-052: sync arb-paper-config target_reset_at from cycle-manifest (no reset)",
    )
    args = ap.parse_args()
    if args.sync_target:
        cfg = load_json(ARB_CFG)
        manifest = load_manifest()
        changed = sync_arb_config_cycle_target(cfg, manifest)
        if changed:
            save_json(ARB_CFG, cfg)
        print(
            json.dumps(
                {
                    "ok": True,
                    "sync_target": True,
                    "changed": changed,
                    "target_reset_at": resolve_target_reset_at(cfg, manifest),
                },
                indent=2,
            )
        )
        return 0
    out = run_reset(args.reason, args.dry_run, args.force)
    print(json.dumps(out, indent=2))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
