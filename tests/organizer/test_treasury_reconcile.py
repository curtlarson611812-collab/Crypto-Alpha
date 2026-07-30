#!/usr/bin/env python3
"""Treasury streams reconciliation tests."""
from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PKG))


class TestTreasuryStreamsReconcile(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self._prev = os.environ.get("MT_STATE")
        os.environ["MT_STATE"] = str(self.root)

        treasury = self.root / "treasury"
        treasury.mkdir(parents=True)
        scout = self.root / "knowledge" / "moltbook-scout"
        scout.mkdir(parents=True)

        manifest = {
            "schema_version": "2.0",
            "last_refresh": "2026-07-28T12:00:00+00:00",
            "wallets": {
                "near_ai_market": {"balance_near": "11.0", "status": "funded", "refreshed_at": "2026-07-28T12:00:00+00:00"},
                "evm_base_scout": {"balance_eth": "0.05", "status": "funded", "refreshed_at": "2026-07-28T12:00:00+00:00"},
                "solana_scout": {"balance_sol": "2.100000", "status": "funded", "refreshed_at": "2026-07-28T12:00:00+00:00"},
            },
        }
        (treasury / "wallet-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        (scout / "near-earn-latest.json").write_text(
            json.dumps({"ts": "2026-07-28T11:00:00+00:00", "pending_n_after": 14}, indent=2) + "\n"
        )
        (scout / "arb-paper-latest.json").write_text(
            json.dumps({"state": {"started_at": "2026-07-27T11:00:00+00:00", "trades": 0}}, indent=2) + "\n"
        )
        streams = {
            "schema_version": "1.0",
            "streams": [
                {"id": "REV-CRYPTO-ACK-MOLTSEA-001", "opensea_secondary": {"scrape_at": "2026-07-19T01:28:06+00:00"}},
                {"id": "REV-CRYPTO-NEAR-001"},
            ],
        }
        (treasury / "crypto-revenue-streams.json").write_text(json.dumps(streams, indent=2) + "\n")

        import organizer.treasury as tr

        importlib.reload(tr)
        self.tr = tr

    def tearDown(self):
        if self._prev is None:
            os.environ.pop("MT_STATE", None)
        else:
            os.environ["MT_STATE"] = self._prev
        self._td.cleanup()

    def test_reconcile_updates_solana_and_os_age(self):
        out = self.tr.reconcile_streams_from_manifest()
        self.assertEqual(out.get("status"), "ok")
        doc = json.loads((Path(os.environ["MT_STATE"]) / "treasury" / "crypto-revenue-streams.json").read_text())
        rec = doc["last_manifest_reconciliation"]
        self.assertEqual(rec["solana_sol"], "2.100000")
        self.assertGreater(rec.get("opensea_scrape_age_h") or 0, 200)
        self.assertIn("2.100000", doc["streams"][1]["last_cycle_note"] or doc["streams"][0]["last_cycle_note"])


if __name__ == "__main__":
    unittest.main()
