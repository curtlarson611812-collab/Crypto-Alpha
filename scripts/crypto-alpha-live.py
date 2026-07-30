#!/usr/bin/env python3
"""CLI for live meme pilot — mirror paper FAUCET_ON opens on Base scout."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crypto_alpha_live as live_mod  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Crypto Alpha live pilot (Base scout, mirrors paper)")
    ap.add_argument("--dry-run", action="store_true", help="Log actions without sending txs")
    ap.add_argument("--enable", action="store_true", help="Set enabled=true in live config")
    ap.add_argument("--arm", action="store_true", help="Set enabled+execute_swaps (owner authorization)")
    ap.add_argument("--status", action="store_true", help="Print config + live book summary")
    args = ap.parse_args()

    cfg_path = live_mod.CONFIG_PATH
    cfg = live_mod.load_config()

    if args.enable:
        cfg["enabled"] = True
        cfg["mode"] = "MIRROR"
        cfg["owner_authorized_at"] = live_mod.iso()
        live_mod.save_json(cfg_path, cfg)
        print(json.dumps({"ok": True, "enabled": True}, indent=2))
        return 0

    if args.arm:
        cfg["enabled"] = True
        cfg["execute_swaps"] = True
        cfg["mode"] = "LIVE"
        cfg["owner_authorized_at"] = live_mod.iso()
        live_mod.save_json(cfg_path, cfg)
        print(json.dumps({"ok": True, "armed": True, "max_position_eth": cfg.get("max_position_eth")}, indent=2))
        return 0

    if args.status:
        cfg = live_mod.load_config()
        book = live_mod.load_live_book()
        print(
            json.dumps(
                {
                    "config": cfg,
                    "base_scout": live_mod.scout_address(cfg),
                    "solana_scout": live_mod.solana_scout_pubkey(),
                    "sizing": live_mod.sizing_preview(cfg),
                    "live_open": len(book.get("open") or []),
                    "live_closed": len(book.get("closed") or []),
                    "mirrored_paper_ids": book.get("mirrored_paper_ids"),
                },
                indent=2,
            )
        )
        return 0

    out = live_mod.sync_live_from_paper(dry_run=args.dry_run or not cfg.get("execute_swaps"))
    print(json.dumps(out, indent=2))
    return 0 if out.get("status") != "error" else 1


if __name__ == "__main__":
    raise SystemExit(main())
