#!/usr/bin/env python3
"""Unit tests for dexscreener_client cache + pacing."""
from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import dexscreener_client as ds  # noqa: E402


class DexscreenerClientTests(unittest.TestCase):
    def setUp(self) -> None:
        ds._mem_cache.clear()
        ds._stats.update({"requests": 0, "cache_hits": 0, "retries_429": 0, "errors": 0})

    def test_cache_hit_avoids_second_request(self) -> None:
        calls = {"n": 0}

        def fake_urlopen(req, timeout=25.0):
            calls["n"] += 1

            class R:
                def read(self):
                    return b'{"pairs":[]}'

                def __enter__(self):
                    return self

                def __exit__(self, *a):
                    pass

            return R()

        with patch("urllib.request.urlopen", fake_urlopen):
            url = "https://api.dexscreener.com/latest/dex/tokens/abc"
            ds.http_json(url, cache_ttl=60)
            ds.http_json(url, cache_ttl=60)
        self.assertEqual(calls["n"], 1)
        self.assertGreaterEqual(ds.stats_snapshot()["cache_hits"], 1)

    def test_throttle_enforces_min_interval(self) -> None:
        ds.MIN_INTERVAL_S = 0.2

        def fake_urlopen(req, timeout=25.0):
            class R:
                def read(self):
                    return b"[]"

                def __enter__(self):
                    return self

                def __exit__(self, *a):
                    pass

            return R()

        with patch("urllib.request.urlopen", fake_urlopen):
            t0 = time.monotonic()
            ds.http_json("https://api.dexscreener.com/token-boosts/latest/v1", cache_ttl=0)
            ds.http_json("https://api.dexscreener.com/token-boosts/top/v1", cache_ttl=0)
            elapsed = time.monotonic() - t0
        self.assertGreaterEqual(elapsed, 0.15)


if __name__ == "__main__":
    unittest.main()
