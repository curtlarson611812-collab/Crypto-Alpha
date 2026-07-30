#!/usr/bin/env python3
"""Parallel pilot policy + funnel helpers."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import crypto_alpha_pilots as pilots_mod
import crypto_alpha_rules as rules_mod


class TestPilotPolicy(unittest.TestCase):
    def test_control_pilot_uses_base_policy_hash(self):
        base = rules_mod.load_active_policy(force=True)
        spec = pilots_mod.PilotSpec(
            pilot_id="A",
            slug="control",
            label="Control",
            role="baseline",
            primary=True,
            rule_overrides={},
            paths=pilots_mod._legacy_paths("A", "control"),
        )
        policy = spec.policy(base)
        self.assertEqual(policy.policy_hash, base.policy_hash)

    def test_override_pilot_distinct_hash(self):
        base = rules_mod.load_active_policy(force=True)
        spec = pilots_mod.PilotSpec(
            pilot_id="B",
            slug="k2-fast",
            label="K2",
            role="test",
            primary=False,
            rule_overrides={"persistence_marks_required": 2},
            paths=pilots_mod._pilot_dir_paths("B", "k2-fast"),
        )
        policy = spec.policy(base)
        self.assertNotEqual(policy.policy_hash, base.policy_hash)
        self.assertEqual(policy.rules.get("persistence_marks_required"), 2)


class TestFunnelVetoes(unittest.TestCase):
    def test_phase_skip_not_double_counted(self):
        logs = [
            {
                "decision": "SKIP",
                "vetoes": ["HARD_PHASE_VETO"],
                "phase": "MIXED",
            }
        ]
        counts = pilots_mod._count_vetoes(logs, "SKIP")
        self.assertEqual(counts.get("HARD_PHASE_VETO"), 1)
        self.assertNotIn("phase:MIXED", counts)


if __name__ == "__main__":
    unittest.main()
