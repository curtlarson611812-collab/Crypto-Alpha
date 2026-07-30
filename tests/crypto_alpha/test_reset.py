#!/usr/bin/env python3
"""Dry-run paper reset with isolated MT_ALPHA_ROOT."""
from __future__ import annotations

import importlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
LIVE_STRATEGY = Path("/data/state/knowledge/crypto-alpha/strategy")
LIVE_POLICY = LIVE_STRATEGY / "policies" / "cycle1-legacy.json"
LIVE_ACTIVE = LIVE_STRATEGY / "active-policy.json"
LIVE_TEMPLATE = LIVE_STRATEGY / "templates" / "cycle2-entry-v1.template.json"


def _load_reset_module():
    spec = importlib.util.spec_from_file_location(
        "crypto_alpha_paper_reset",
        SCRIPTS / "crypto-alpha-paper-reset.py",
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["crypto_alpha_paper_reset"] = mod
    spec.loader.exec_module(mod)
    return mod


class TestPaperResetDryRun(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self._prev_root = os.environ.get("MT_ALPHA_ROOT")
        self._prev_arb = os.environ.get("MT_ARB_CFG")
        os.environ["MT_ALPHA_ROOT"] = str(self.root)

        (self.root / "strategy" / "policies").mkdir(parents=True)
        (self.root / "strategy" / "templates").mkdir(parents=True)
        (self.root / "paper").mkdir(parents=True)
        shutil.copy2(LIVE_POLICY, self.root / "strategy" / "policies" / "cycle1-legacy.json")
        # Mirror whatever policy active-policy.json points at (hash changes when policy ships).
        active_doc = json.loads(LIVE_ACTIVE.read_text(encoding="utf-8"))
        active_rel = str(active_doc.get("relative_path") or "").lstrip("/")
        if active_rel:
            active_src = LIVE_STRATEGY / active_rel
            if active_src.is_file():
                dest_active = self.root / "strategy" / active_rel
                dest_active.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(active_src, dest_active)
                os.chmod(dest_active, 0o644)
        shutil.copy2(LIVE_ACTIVE, self.root / "strategy" / "active-policy.json")
        os.chmod(self.root / "strategy" / "active-policy.json", 0o644)
        shutil.copy2(LIVE_TEMPLATE, self.root / "strategy" / "templates" / "cycle2-entry-v1.template.json")

        policy_doc = json.loads(LIVE_POLICY.read_text(encoding="utf-8"))
        (self.root / "paper" / "meme-book.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "cash_usdc": 500.0,
                    "paper_equity_usdc": 500.0,
                    "open": [],
                    "closed": [],
                    "stats": {"trades": 0, "net_pnl_usdc": 0.0},
                    "rules": policy_doc["rules"],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (self.root / "paper" / "cycle-manifest.json").write_text(
            json.dumps({"schema_version": "1.0", "current_cycle": 1}, indent=2) + "\n",
            encoding="utf-8",
        )
        (self.root / "paper" / "watchlist.json").write_text('{"items":[1]}\n', encoding="utf-8")
        (self.root / "paper" / "engine-state.json").write_text('{"cursor":{"n":1}}\n', encoding="utf-8")
        (self.root / "paper" / "entry-journal.json").write_text(
            json.dumps({"schema_version": "1.0", "records": [{"event": "old"}]}, indent=2) + "\n",
            encoding="utf-8",
        )
        (self.root / "paper" / "candidate-decisions.jsonl").write_text('{"event":"cand"}\n', encoding="utf-8")

        arb_dir = self.root / "arb"
        arb_dir.mkdir()
        state_path = arb_dir / "state.json"
        state_path.write_text(
            json.dumps({"started_at": "2020-01-01T00:00:00+00:00", "equity_usdc": 2000.0}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        arb_cfg = {
            "paper_equity_usdc": 2000.0,
            "proven_gate": {"min_runtime_h": 48},
            "paths": {"state": str(state_path)},
        }
        self.arb_cfg_path = self.root / "arb-paper-config.json"
        self.arb_cfg_path.write_text(json.dumps(arb_cfg, indent=2) + "\n", encoding="utf-8")
        os.environ["MT_ARB_CFG"] = str(self.arb_cfg_path)

        import crypto_alpha_io as caio
        import crypto_alpha_rules as cr

        importlib.reload(cr)
        importlib.reload(caio)
        self.reset = _load_reset_module()

    def tearDown(self):
        if self._prev_root is None:
            os.environ.pop("MT_ALPHA_ROOT", None)
        else:
            os.environ["MT_ALPHA_ROOT"] = self._prev_root
        if self._prev_arb is None:
            os.environ.pop("MT_ARB_CFG", None)
        else:
            os.environ["MT_ARB_CFG"] = self._prev_arb
        import crypto_alpha_rules as cr
        import crypto_alpha_io as caio

        importlib.reload(cr)
        importlib.reload(caio)
        self._td.cleanup()

    def test_dry_run_materializes_policy_path_without_writes(self):
        active_before = (self.root / "strategy" / "active-policy.json").read_text(encoding="utf-8")
        watch_before = (self.root / "paper" / "watchlist.json").read_text(encoding="utf-8")

        out = self.reset.run_reset("unit_dry_run", dry_run=True, force=True)
        self.assertTrue(out.get("ok"), out)
        self.assertTrue(out.get("dry_run"))
        self.assertEqual(out.get("to_cycle"), 2)
        self.assertEqual(out.get("policy_id"), "CYCLE2_ENTRY_FOCUS")
        self.assertRegex(out.get("policy_hash12") or "", r"^[0-9a-f]{12}$")
        path = Path(out["policy_path"])
        self.assertEqual(path.name, f"cycle2-entry-v1-{out['policy_hash12']}.json")
        self.assertFalse(path.exists())
        self.assertEqual(
            (self.root / "strategy" / "active-policy.json").read_text(encoding="utf-8"),
            active_before,
        )
        self.assertEqual((self.root / "paper" / "watchlist.json").read_text(encoding="utf-8"), watch_before)

        doc, full_hash, short = self.reset.materialize_cycle2_policy(
            paper_cycle=2,
            meme_book=json.loads((self.root / "paper" / "meme-book.json").read_text()),
        )
        self.assertEqual(short, out["policy_hash12"])
        self.assertEqual(full_hash, out["policy_hash"])
        # Cycle-2 entry pin from template
        self.assertEqual(doc["rules"]["hard_entry_phases_allowed"], ["FAUCET_ON"])
        self.assertEqual(doc["rules"]["adapt_mode"], "log_only")
        # Exits frozen from cycle-1 active policy / book
        self.assertEqual(doc["rules"]["stop_loss_pct"], -20.0)
        self.assertEqual(doc["rules"]["drip_exit_min_mult"], 1.03)

    def test_runtime_guard_blocks_flatten(self):
        """U-053: sub-48h reset must not flatten meme opens."""
        recent = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S+00:00")
        state_path = self.root / "arb" / "state.json"
        state_path.write_text(
            json.dumps({"started_at": recent, "equity_usdc": 2000.0}, indent=2) + "\n",
            encoding="utf-8",
        )
        manifest_path = self.root / "paper" / "cycle-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["cycle_started_at"] = recent
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        book_path = self.root / "paper" / "meme-book.json"
        book = json.loads(book_path.read_text(encoding="utf-8"))
        book["open"] = [
            {
                "id": "MEME-test-open",
                "entry_px": 1.0,
                "mark_px": 1.05,
                "size_usdc": 50.0,
            }
        ]
        book_path.write_text(json.dumps(book, indent=2) + "\n", encoding="utf-8")

        out = self.reset.run_reset("unit_runtime_guard", dry_run=False, force=False)
        self.assertFalse(out.get("ok"), out)
        self.assertEqual(out.get("error"), "runtime_below_48h")

        after = json.loads(book_path.read_text(encoding="utf-8"))
        self.assertEqual(len(after.get("open") or []), 1)

    def test_sync_arb_config_cycle_target(self):
        manifest = self.reset.load_manifest()
        manifest["target_reset_at"] = "2026-07-29T11:00:39+00:00"
        manifest["current_cycle"] = 3
        cfg = json.loads(self.arb_cfg_path.read_text(encoding="utf-8"))
        cfg.setdefault("paper_cycle", {})["target_reset_utc"] = "2026-07-27T11:00:00+00:00"
        changed = self.reset.sync_arb_config_cycle_target(cfg, manifest)
        self.assertTrue(changed)
        self.assertEqual(cfg["paper_cycle"]["target_reset_at"], "2026-07-29T11:00:39+00:00")
        self.assertNotIn("target_reset_utc", cfg["paper_cycle"])


if __name__ == "__main__":
    unittest.main()
