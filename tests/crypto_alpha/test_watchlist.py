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

    def test_k3_persistence_uses_pair_age_on_mark_samples(self):
        """Mark persistence must pass h1/age into faucet gate (PUPPSIDE-class decay fix)."""
        book = {"cash_usdc": 500, "open": [], "max_positions": 5, "max_per_position_usdc": 50}
        wl = st.empty_watchlist()
        rules = {
            "persistence_marks_required": 3,
            "min_liq_usd": 1000,
            "max_new_per_cycle": 5,
            "watchlist_ttl_min": 15,
            "hard_entry_phases_allowed": ["FAUCET_ON"],
            "max_watchlist_items": 20,
            "faucet_hard_gate_enabled": True,
            "faucet_entry_min_h1_pct": 0.0,
            "faucet_entry_min_buy_sell_m5": 1.45,
            "faucet_entry_min_pair_age_min": 15.0,
        }
        base = datetime.now(timezone.utc)
        ts = base.isoformat()
        ev = st.CandidateEvent(
            event_id="agegate1",
            ts=ts,
            chain="solana",
            token="mint1",
            pair_address="pair1",
            entry_pattern="boost_faucet",
            features={
                "phase": "FAUCET_ON",
                "entry_score": 15.0,
                "symbol": "PUP",
                "velocity": {
                    "phase": "FAUCET_ON",
                    "m5_pct": 5.0,
                    "h1_pct": 20.0,
                    "buy_sell_m5": 1.5,
                    "buys_m5": 10,
                    "vol_m5": 1000,
                    "pair_age_min": 120.0,
                },
            },
            rules_hash="rh",
        )
        eng = st.empty_engine_state()
        st.apply_candidate_events(eng, wl, [ev], rules)
        vel = {
            "phase": "FAUCET_ON",
            "m5_pct": 5.0,
            "h1_pct": 20.0,
            "buy_sell_m5": 1.5,
            "buys_m5": 10,
            "vol_m5": 1000,
            "pair_age_min": 120.0,
        }
        from unittest.mock import patch

        for i in range(3):
            mark_ts = (base + timedelta(seconds=60 * (i + 1))).isoformat()
            snap = st.MarketSnapshot(
                chain="solana",
                pair_address="pair1",
                observed_at=mark_ts,
                price_usd=1.0,
                liq_usd=10000,
                velocity=dict(vel),
            )
            with patch.object(st, "_iso_now", return_value=mark_ts):
                st.apply_market_snapshots(book, wl, [snap], rules)
        self.assertEqual(len(wl["items"]), 1)
        self.assertEqual(int(wl["items"][0]["consecutive_faucet_marks"]), 3)


if __name__ == "__main__":
    unittest.main()
