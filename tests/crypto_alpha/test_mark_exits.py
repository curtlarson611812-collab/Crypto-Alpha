#!/usr/bin/env python3
import unittest

import crypto_alpha_safety as safe


class TestMarkExitsSafety(unittest.TestCase):
    def test_classify_stop_class(self):
        t = safe.classify_toxicity(
            exit_reason="stop_loss",
            pnl_usdc=-10,
            entry_phase="MIXED",
            peak_mult=0.9,
        )
        self.assertEqual(t, "stop_class")

    def test_classify_rug(self):
        t = safe.classify_toxicity(
            exit_reason="unpriceable_rug",
            pnl_usdc=-5,
            entry_phase="FAUCET_ON",
            peak_mult=1.0,
        )
        self.assertEqual(t, "rug_class")

    def test_quote_failure_streak_resets(self):
        pos = {"quote_failure_streak": 2}
        safe.bump_quote_failure_streak(pos, True)
        self.assertEqual(pos["quote_failure_streak"], 0)


if __name__ == "__main__":
    unittest.main()
