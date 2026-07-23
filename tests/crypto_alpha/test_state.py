#!/usr/bin/env python3
import unittest

import crypto_alpha_state as st


class TestState(unittest.TestCase):
    def test_canonical_asset_key_evm_lower(self):
        k = st.canonical_asset_key("base", "0xAbC", "0xPair")
        self.assertIn("0xabc", k)

    def test_candidate_event_id_stable(self):
        a = st.candidate_event_id("solana", "mint", "pair", "bucket1")
        b = st.candidate_event_id("solana", "mint", "pair", "bucket1")
        self.assertEqual(a, b)

    def test_reconcile_removes_watchlist_when_open(self):
        book = {"open": [{"entry_event_id": "e1"}]}
        wl = {"items": [{"id": "w1", "parent_event_id": "e1"}]}
        journal = {"records": []}
        notes = st.reconcile_entry_commits(book, wl, journal)
        self.assertEqual(len(wl["items"]), 0)
        self.assertTrue(any("watchlist_cleanup" in n for n in notes))


if __name__ == "__main__":
    unittest.main()
