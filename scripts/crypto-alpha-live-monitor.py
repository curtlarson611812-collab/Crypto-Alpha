#!/usr/bin/env python3
"""Monitor live trades — report status; halt-on-loss is automatic in mark loop."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crypto_alpha_live as live_mod  # noqa: E402


def tail_jsonl(path: Path, n: int = 15) -> list:
    if not path.is_file():
        return []
    lines = path.read_text(errors="replace").strip().splitlines()
    out = []
    for line in lines[-n:]:
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def print_report() -> None:
    mon = live_mod.load_monitor()
    book = live_mod.load_live_book()
    cfg = live_mod.load_config()
    print(json.dumps({
        "monitor": mon,
        "halted": live_mod.is_halted(cfg),
        "halt_reason": cfg.get("halt_reason"),
        "live_open": book.get("open"),
        "live_closed_n": len(book.get("closed") or []),
        "live_stats": book.get("stats"),
        "sizing": live_mod.sizing_preview(cfg),
        "recent_trades": tail_jsonl(live_mod.TRADE_LOG, 10),
    }, indent=2))


def main() -> int:
    ap = argparse.ArgumentParser(description="Live execution status (mark loop handles sync)")
    ap.add_argument("--report", action="store_true", help="Print monitor report (default)")
    ap.add_argument("--sync", action="store_true", help="Run one live sync cycle manually")
    ap.add_argument("--resume", action="store_true", help="Clear halt-on-loss (operator resume buys)")
    args = ap.parse_args()

    if args.resume:
        cfg = live_mod.load_config()
        cfg["halted"] = False
        cfg.pop("halt_reason", None)
        cfg.pop("halt_at", None)
        cfg.pop("halt_pnl_sol", None)
        cfg.pop("halt_symbol", None)
        live_mod.save_json(live_mod.CONFIG_PATH, cfg)
        mon = live_mod.load_monitor()
        mon["status"] = "monitoring"
        mon.pop("halt_reason", None)
        live_mod.save_monitor(mon)
        print(json.dumps({"ok": True, "resumed": True}, indent=2))
        return 0

    if args.sync:
        out = live_mod.sync_live_from_paper()
        print(json.dumps(out, indent=2))
        return 0

    print_report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
