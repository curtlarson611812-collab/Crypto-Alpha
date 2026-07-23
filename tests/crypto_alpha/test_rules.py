#!/usr/bin/env python3
import importlib
import os
import unittest

import crypto_alpha_rules as cr


class TestRules(unittest.TestCase):
    def setUp(self):
        os.environ.pop("MT_ALPHA_ROOT", None)
        importlib.reload(cr)

    def test_load_cycle1_policy(self):
        p = cr.load_active_policy(force=True)
        self.assertEqual(p.policy_id, "CYCLE1_LEGACY")
        self.assertIn("min_liq_usd", p.rules)

    def test_entries_control_default(self):
        ok, reason = cr.entries_enabled()
        self.assertTrue(ok or reason)


if __name__ == "__main__":
    unittest.main()
