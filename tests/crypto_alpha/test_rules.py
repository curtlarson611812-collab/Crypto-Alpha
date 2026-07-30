#!/usr/bin/env python3
import importlib
import os
import unittest

import crypto_alpha_rules as cr


class TestRules(unittest.TestCase):
    def setUp(self):
        os.environ.pop("MT_ALPHA_ROOT", None)
        importlib.reload(cr)

    def test_load_active_policy(self):
        p = cr.load_active_policy(force=True)
        self.assertIn(p.policy_id, ("CYCLE1_LEGACY", "CYCLE2_ENTRY_FOCUS"))
        self.assertIn("min_liq_usd", p.rules)

    def test_entries_control_default(self):
        ok, reason = cr.entries_enabled()
        self.assertTrue(ok or reason)

    def test_u050_blocks_ancient_pair(self):
        vel = {"phase": "FAUCET_ON", "pair_age_min": 12000.0}
        veto = cr.faucet_entry_quality_veto(vel, entry_score=15.0, boost_amount=100, entry_pattern="boost_faucet")
        self.assertIsNotNone(veto)
        self.assertIn("U-050", veto or "")

    def test_u051_blocks_marginal_boost(self):
        vel = {"phase": "FAUCET_ON", "pair_age_min": 120.0}
        veto = cr.faucet_entry_quality_veto(vel, entry_score=9.5, boost_amount=10, entry_pattern="boost_faucet")
        self.assertIsNotNone(veto)
        self.assertIn("U-051", veto or "")

    def test_u051_allows_high_score(self):
        vel = {"phase": "FAUCET_ON", "pair_age_min": 120.0}
        veto = cr.faucet_entry_quality_veto(vel, entry_score=10.5, boost_amount=10, entry_pattern="boost_faucet")
        self.assertIsNone(veto)

    def test_u050_blocks_howl_age(self):
        """$HOWL ~7024m slipped 7d cap; 4d cap catches it."""
        vel = {"phase": "FAUCET_ON", "pair_age_min": 7024.8}
        veto = cr.faucet_entry_quality_veto(vel, entry_score=15.0, boost_amount=100, entry_pattern="boost_faucet")
        self.assertIsNotNone(veto)
        self.assertIn("U-050", veto or "")

    def test_u054_blocks_howl_profile(self):
        """HOWL: aged ~7024m, boost=30 floor, score 10.128 — weak_faucet prey."""
        vel = {"phase": "FAUCET_ON", "pair_age_min": 7024.8}
        veto = cr.faucet_entry_quality_veto(vel, entry_score=10.128, boost_amount=30, entry_pattern="boost_faucet")
        self.assertIsNotNone(veto)
        self.assertTrue("U-050" in (veto or "") or "U-054" in (veto or ""))

    def test_u054_allows_young_danny_profile(self):
        """DANNY winner: ~879m, boost=30, score 9.358 — U-051 only (young enough for U-054)."""
        vel = {"phase": "FAUCET_ON", "pair_age_min": 879.3}
        veto = cr.faucet_entry_quality_veto(vel, entry_score=9.358, boost_amount=30, entry_pattern="boost_faucet")
        self.assertIsNotNone(veto)
        self.assertIn("U-051", veto or "")
        self.assertNotIn("U-054", veto or "")

    def test_u049_blocks_catwifaura_profile(self):
        """CatWifAura: 81m h1 48.33 m5 33.54 — mid-aged parabolic prey."""
        vel = {"phase": "FAUCET_ON", "pair_age_min": 81.4, "h1_pct": 48.33, "m5_pct": 33.54}
        veto = cr.faucet_entry_quality_veto(vel, entry_score=15.915, boost_amount=100, entry_pattern="boost_faucet")
        self.assertIsNotNone(veto)
        self.assertIn("U-049", veto or "")

    def test_u049_allows_duky_profile(self):
        """duky winner: 1658m h1 13.75 — aged but not parabolic."""
        vel = {"phase": "FAUCET_ON", "pair_age_min": 1658.9, "h1_pct": 13.75, "m5_pct": 2.05}
        veto = cr.faucet_entry_quality_veto(vel, entry_score=16.055, boost_amount=100, entry_pattern="boost_faucet")
        self.assertIsNone(veto)

    def test_faucet_hard_gate_blocks_weak_bs(self):
        vel = {"phase": "FAUCET_ON", "pair_age_min": 81.4, "h1_pct": 20.0, "buy_sell_m5": 1.416}
        rules = {"faucet_hard_gate_enabled": True, "faucet_entry_min_buy_sell_m5": 1.45}
        veto = cr.faucet_hard_gate_veto(vel, rules)
        self.assertIsNotNone(veto)
        self.assertIn("FAUCET_GATE_BS", veto or "")

    def test_paper_cycle_can_open(self):
        book = {"cycle_new_opens": 1}
        rules = {"max_new_per_cycle": 1}
        ok, reason = cr.paper_cycle_can_open(book, rules)
        self.assertFalse(ok)
        self.assertIn("max_new_per_cycle", reason)
        book["cycle_new_opens"] = 0
        ok, _ = cr.paper_cycle_can_open(book, rules)
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
