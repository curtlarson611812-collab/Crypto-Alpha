#!/usr/bin/env python3
"""Sense candidate queue — hard phase filter."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

spec = importlib.util.spec_from_file_location("sense", SCRIPTS / "crypto-alpha-sense.py")
sense = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(sense)


class TestSenseHardPhaseQueue(unittest.TestCase):
    def test_decisions_only_skips_mixed_when_faucet_only(self):
        """MIXED boost_scored must not hit candidate stream when policy is FAUCET-only."""
        book = {
            "rules": {
                "hard_entry_phases_allowed": ["FAUCET_ON"],
                "min_entry_score": 7.0,
                "min_liq_usd": 5000.0,
                "max_new_per_cycle": 5,
                "allow_chains": ["solana"],
                "faucet_hard_gate_enabled": True,
                "faucet_entry_min_h1_pct": 0.0,
                "faucet_entry_min_buy_sell_m5": 1.45,
                "faucet_entry_min_pair_age_min": 15.0,
            },
            "open": [],
            "cash_usdc": 500.0,
            "cycle_new_opens": 0,
            "max_positions": 5,
            "max_per_position_usdc": 50.0,
        }
        boost = {
            "chainId": "solana",
            "tokenAddress": "So11111111111111111111111111111111111111112",
            "amount": 100,
        }
        snap = {
            "chainId": "solana",
            "pairAddress": "pairMixed1",
            "priceUsd": "0.001",
            "liquidity": {"usd": 50000},
            "priceChange": {"m5": 1.0, "h1": 10.0},
            "volume": {"m5": 1000, "h1": 5000},
            "txns": {"m5": {"buys": 10, "sells": 5}, "h1": {"buys": 50, "sells": 30}},
            "pairCreatedAt": sense.now().timestamp() * 1000 - 120 * 60 * 1000,
            "baseToken": {"symbol": "MIXEDTOK"},
        }
        resolved = (50000.0, 0.001, "pairMixed1", "MIXEDTOK", snap)

        with patch.object(sense.ds, "best_pair_for_token", return_value=resolved):
            with patch.object(sense, "normalize_boost", return_value={
                "chain": "solana",
                "token": boost["tokenAddress"],
                "amount": 100,
                "symbol": "MIXEDTOK",
            }):
                with patch.object(sense, "recent_stop_symbols", return_value=set()):
                    with patch.object(sense, "recent_drip_exit_symbols", return_value=set()):
                        with patch.object(sense, "recent_drip_exit_mints", return_value=set()):
                            with patch.object(sense, "recent_scale_drip_win_symbols", return_value=set()):
                                with patch.object(sense, "profitable_symbol_mints", return_value={}):
                                    with patch.object(sense, "symbol_score_skip_counts", return_value={}):
                                        with patch.object(sense, "symbol_close_count", return_value=0):
                                            with patch.object(sense, "lesson"):
                                                rows = sense.maybe_open_from_boosts(
                                                    book,
                                                    [boost],
                                                    [],
                                                    decisions_only=True,
                                                    rules_hash="testhash",
                                                )
        self.assertEqual(rows, [])

    def test_decisions_only_queues_faucet_on(self):
        book = {
            "rules": {
                "hard_entry_phases_allowed": ["FAUCET_ON"],
                "min_entry_score": 7.0,
                "min_liq_usd": 5000.0,
                "max_new_per_cycle": 5,
                "allow_chains": ["solana"],
                "faucet_hard_gate_enabled": True,
                "faucet_entry_min_h1_pct": 0.0,
                "faucet_entry_min_buy_sell_m5": 1.45,
                "faucet_entry_min_pair_age_min": 15.0,
            },
            "open": [],
            "cash_usdc": 500.0,
            "cycle_new_opens": 0,
            "max_positions": 5,
            "max_per_position_usdc": 50.0,
        }
        boost = {
            "chainId": "solana",
            "tokenAddress": "So11111111111111111111111111111111111111112",
            "amount": 100,
        }
        snap = {
            "chainId": "solana",
            "pairAddress": "pairFaucet1",
            "priceUsd": "0.001",
            "liquidity": {"usd": 50000},
            "priceChange": {"m5": 5.0, "h1": 10.0},
            "volume": {"m5": 1000, "h1": 5000},
            "txns": {"m5": {"buys": 10, "sells": 5}, "h1": {"buys": 50, "sells": 30}},
            "pairCreatedAt": sense.now().timestamp() * 1000 - 120 * 60 * 1000,
            "baseToken": {"symbol": "FAUCETOK"},
        }
        resolved = (50000.0, 0.001, "pairFaucet1", "FAUCETOK", snap)

        with patch.object(sense.ds, "best_pair_for_token", return_value=resolved):
            with patch.object(sense, "normalize_boost", return_value={
                "chain": "solana",
                "token": boost["tokenAddress"],
                "amount": 100,
                "symbol": "FAUCETOK",
            }):
                with patch.object(sense, "recent_stop_symbols", return_value=set()):
                    with patch.object(sense, "recent_drip_exit_symbols", return_value=set()):
                        with patch.object(sense, "recent_drip_exit_mints", return_value=set()):
                            with patch.object(sense, "recent_scale_drip_win_symbols", return_value=set()):
                                with patch.object(sense, "profitable_symbol_mints", return_value={}):
                                    with patch.object(sense, "symbol_score_skip_counts", return_value={}):
                                        with patch.object(sense, "symbol_close_count", return_value=0):
                                            with patch.object(sense, "lesson"):
                                                rows = sense.maybe_open_from_boosts(
                                                    book,
                                                    [boost],
                                                    [],
                                                    decisions_only=True,
                                                    rules_hash="testhash",
                                                )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["decision"], "QUEUE_FOR_WATCH")
        self.assertEqual((rows[0].get("features") or {}).get("phase"), "FAUCET_ON")
        self.assertEqual(rows[0].get("entry_pattern"), "boost_faucet")


if __name__ == "__main__":
    unittest.main()
