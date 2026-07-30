#!/usr/bin/env python3
"""Tests for post-exit trade follow queue."""
import importlib
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import crypto_alpha_follow as follow


class TestTradeFollow(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        os.environ["MT_ALPHA_ROOT"] = str(self.root)
        importlib.reload(follow)

    def tearDown(self):
        os.environ.pop("MT_ALPHA_ROOT", None)
        self._td.cleanup()
        importlib.reload(follow)

    def _close_event(self, pid="MEME-1", symbol="TEST"):
        return {
            "type": "close",
            "id": pid,
            "symbol": symbol,
            "chain": "solana",
            "token": "tok",
            "pair_address": "pair123",
            "entry_px": 1.0,
            "exit_px": 1.05,
            "peak_mult": 1.06,
            "exit_reason": "drip_exit",
            "pnl_usdc": 2.5,
            "size_usdc": 50.0,
            "closed_at": datetime.now(timezone.utc).isoformat(),
            "entry_phase": "FAUCET_ON",
            "pattern": "boost_faucet+drip",
        }

    def test_register_skips_partial_still_open(self):
        ev = self._close_event()
        reg = follow.register_closes_from_events([ev], {ev["id"]}, {"trade_follow_hours": 1})
        self.assertEqual(reg, [])
        self.assertEqual(len(follow.load_queue().get("items") or []), 0)

    def test_register_and_mark(self):
        ev = self._close_event()
        self.assertTrue(follow.register_from_close(ev, {"trade_follow_hours": 1}))
        self.assertFalse(follow.register_from_close(ev, {"trade_follow_hours": 1}))

        def snap(chain, pair):
            return {
                "priceUsd": "1.10",
                "priceChange": {"m5": 3, "h1": 10},
                "volume": {"m5": 100, "h1": 500},
                "txns": {"m5": {"buys": 5, "sells": 2}},
            }

        def vel(s):
            return {"phase": "FAUCET_ON", "m5_pct": 3, "buy_sell_m5": 2.5}

        out = follow.mark_follow_queue(snap, vel, max_calls=5)
        self.assertEqual(out["marked"], 1)
        self.assertEqual(out["active"], 1)
        hist = follow.HISTORY_PATH.read_text().strip().splitlines()
        self.assertGreaterEqual(len(hist), 2)
        last = json.loads(hist[-1])
        self.assertEqual(last["kind"], "follow_mark")
        self.assertAlmostEqual(last["mult"], 1.10, places=3)

    def test_expire_writes_follow_end(self):
        ev = self._close_event(pid="MEME-expire")
        q = follow.load_queue()
        q["items"] = [
            {
                **{k: ev[k] for k in ev if k not in ("type",)},
                "exit_mult": 1.05,
                "peak_mult_at_exit": 1.06,
                "closed_at": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
                "follow_until": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
                "marks_n": 2,
                "post_exit_peak_mult": 1.12,
                "last_mult": 1.08,
            }
        ]
        follow.save_queue(q)

        def snap(_c, _p):
            return None

        out = follow.mark_follow_queue(snap, lambda _s: {}, max_calls=5)
        self.assertEqual(out["expired"], 1)
        self.assertEqual(out["active"], 0)
        lines = [json.loads(x) for x in follow.HISTORY_PATH.read_text().splitlines()]
        self.assertTrue(any(x.get("kind") == "follow_end" for x in lines))


if __name__ == "__main__":
    unittest.main()
