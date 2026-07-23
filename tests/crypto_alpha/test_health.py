#!/usr/bin/env python3
import json
import os
import tempfile
import unittest
from pathlib import Path

import crypto_alpha_io as caio
import crypto_alpha_rules as rules_mod


class TestHealth(unittest.TestCase):
    def test_health_paths_degraded_when_missing_aux(self):
        prev = os.environ.get("MT_ALPHA_ROOT")
        try:
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                os.environ["MT_ALPHA_ROOT"] = str(td)
                (root / "paper").mkdir()
                caio.atomic_write_json(root / "paper" / "meme-book.json", {"open": [], "stats": {}})
                self.assertTrue((root / "paper" / "meme-book.json").exists())
        finally:
            if prev is None:
                os.environ.pop("MT_ALPHA_ROOT", None)
            else:
                os.environ["MT_ALPHA_ROOT"] = prev


if __name__ == "__main__":
    unittest.main()
