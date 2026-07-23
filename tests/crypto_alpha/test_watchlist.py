#!/usr/bin/env python3
"""Unit tests for crypto_alpha_state watchlist / persistence."""
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import crypto_alpha_state as st


class TestWatchlistPersistence(unittest.TestCase):
    def test_k1_opens_after_one_accepted_mark(self):
        book = {"cash_usdc": 500, "open": [], "max_positions": 5, "max_per_position_usdc": 50}
        wl = st.empty_watchlist()
        rules = {
            "persistence_marks_required": 1,
            "min_liq_usd": 1000,
            "max_new_per_cycle": 1,
            "watchlist_ttl_min": 15,
            "hard_entry_phases_allowed": ["FAUCET_ON"],
            "max_watchlist_items": 20,
        }
        ts = datetime.now(timezone.utc).isoformat()
        ev = st.CandidateEvent(
            event_id="abc123",
            ts=ts,
            chain="solana",
            token="mint1",
            pair_address="pair1",
            entry_pattern="boost_faucet",
            features={"phase": "FAUCET_ON", "entry_score": 8.0, "symbol": "TST"},
            rules_hash="rh",
        )
        eng = st.empty_engine_state()
        st.apply_candidate_events(eng, wl, [ev], rules)
        snap = st.MarketSnapshot(
            chain="solana",
            pair_address="pair1",
            observed_at=ts,
            price_usd=1.0,
            liq_usd=10000,
            velocity={"phase": "FAUCET_ON", "m5_pct": 2.0, "buy_sell_m5": 1.2, "buys_m5": 5, "vol_m5": 1000},
        )
        st.apply_market_snapshots(book, wl, [snap], rules)
        opens = st.process_watchlist_opens(
            book,
            wl,
            [snap],
            rules,
            {"policy_hash": "rh", "policy_id": "T"},
            max_new=1,
        )
        self.assertEqual(len(opens), 1)
        self.assertEqual(len(book["open"]), 1)
        self.assertEqual(len(wl["items"]), 0)

    def test_hard_phase_veto(self):
        wl = st.empty_watchlist()
        eng = st.empty_engine_state()
        rules = {"hard_entry_phases_allowed": ["FAUCET_ON"], "watchlist_ttl_min": 15, "max_watchlist_items": 5}
        ts = datetime.now(timezone.utc).isoformat()
        ev = st.CandidateEvent(
            event_id="x",
            ts=ts,
            chain="base",
            token="t",
            pair_address="p",
            entry_pattern="boost_scored",
            features={"phase": "MIXED"},
            rules_hash="rh",
        )
        logs = st.apply_candidate_events(eng, wl, [ev], rules)
        self.assertTrue(any(l.get("vetoes") == ["HARD_PHASE_VETO"] for l in logs if l.get("decision") == "SKIP"))


if __name__ == "__main__":
    unittest.main()
