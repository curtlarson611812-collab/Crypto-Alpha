#!/usr/bin/env python3
"""U-055 mid-cup scale helpers and band logic."""
import importlib
import os
import unittest

import crypto_alpha_rules as cr


class TestMidCupScale(unittest.TestCase):
    def setUp(self):
        os.environ.pop("MT_ALPHA_ROOT", None)
        importlib.reload(cr)

    def test_scale_slice_caps_at_remaining(self):
        pos = {"size_usdc": 25.0, "entry_size_usdc": 50.0}
        self.assertEqual(cr.scale_slice_usdc(pos, 0.5), 25.0)

    def test_can_partial_allows_full_remainder(self):
        self.assertTrue(cr.can_partial_scale(25.0, 25.0))

    def test_can_partial_requires_min_take(self):
        self.assertFalse(cr.can_partial_scale(50.0, 3.0))

    def test_policy_mid_cup_validation(self):
        rules = {
            "min_liq_usd": 5000,
            "early_abort_liq_usd": 500,
            "time_stop_h": 6,
            "take_profit_mult": 2.5,
            "stop_loss_pct": -20,
            "trail_activate_mult": 1.4,
            "trail_giveback_pct": 27,
            "allow_chains": ["solana"],
            "min_entry_score": 7,
            "max_new_per_cycle": 1,
            "scale_out_mult": 1.45,
            "scale_out_frac": 0.6,
            "early_scale_enabled": True,
            "early_scale_out_min": 1.08,
            "early_scale_out_max": 1.15,
            "early_scale_out_frac": 0.5,
            "drip_exit_min_mult": 1.03,
            "drip_exit_m5_pct_max": 0.0,
            "drip_exit_buy_sell_max": 0.95,
            "adapt_mode": "log_only",
            "persistence_marks_required": 1,
            "watchlist_ttl_min": 15,
            "hard_entry_phases_allowed": ["FAUCET_ON"],
            "max_positions": 5,
            "max_per_position_usdc": 50,
            "max_watchlist_items": 20,
            "max_pair_calls_per_mark": 30,
            "http_timeout_s": 8,
            "quote_failure_grace_marks": 3,
            "shadow_candidate_limit": 20,
            "llm_write_mode": "proposals_only",
            "boost_score_mode": "legacy_cycle1",
            "shadow_boost_score_mode": "capped_attention",
            "boost_score_cap": 50,
            "rolling20_entry_throttle_enabled": False,
            "allow_auto_tune": False,
            "rolling20_entry_throttle_pnl": -50,
            "position_policy_mode": "active",
            "thesis_expired_enabled": False,
            "weak_cup_protect_enabled": False,
            "mid_cup_scale_enabled": True,
            "mid_cup_scale_min": 1.15,
            "mid_cup_scale_frac": 0.5,
        }
        cr.assert_rules_complete(rules)


if __name__ == "__main__":
    unittest.main()
