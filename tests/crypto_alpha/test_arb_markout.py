#!/usr/bin/env python3
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import crypto_alpha_arb_credibility as arb_cred


class TestArbMarkout(unittest.TestCase):
    def test_signal_id_stable(self):
        opp = {"pair": "ETH-USD", "buy_venue": "coinbase", "sell_venue": "binance", "net_bps": 12.0}
        a = arb_cred.deterministic_signal_id(opp)
        b = arb_cred.deterministic_signal_id(opp)
        self.assertEqual(a, b)

    def test_record_pending_respects_cap(self):
        state = {"pending_signals": []}
        cfg = {"credibility": {"mode": "markout_observation", "max_signals_per_cycle": 1}}
        opps = [
            {"pair": "A", "buy_venue": "c", "sell_venue": "b", "net_bps": 5},
            {"pair": "B", "buy_venue": "c", "sell_venue": "b", "net_bps": 6},
        ]
        added = arb_cred.record_pending_signals(state, opps, cfg)
        self.assertEqual(len(added), 1)
        self.assertEqual(len(state["pending_signals"]), 1)


if __name__ == "__main__":
    unittest.main()
