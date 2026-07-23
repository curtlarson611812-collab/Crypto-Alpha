#!/usr/bin/env python3
import importlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def _load_control_cli():
    """Load crypto-alpha-control.py (hyphenated filename) as a module."""
    spec = importlib.util.spec_from_file_location(
        "crypto_alpha_control_cli",
        SCRIPTS / "crypto-alpha-control.py",
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestControl(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self._prev = os.environ.get("MT_ALPHA_ROOT")
        os.environ["MT_ALPHA_ROOT"] = self._td.name

        import crypto_alpha_io as caio
        import crypto_alpha_rules as cr

        importlib.reload(cr)
        importlib.reload(caio)
        sys.modules.pop("crypto_alpha_control_cli", None)
        self.ctl = _load_control_cli()
        self.root = Path(self._td.name)

    def tearDown(self):
        if self._prev is None:
            os.environ.pop("MT_ALPHA_ROOT", None)
        else:
            os.environ["MT_ALPHA_ROOT"] = self._prev
        self._td.cleanup()
        import crypto_alpha_io as caio
        import crypto_alpha_rules as cr

        importlib.reload(cr)
        importlib.reload(caio)

    def test_load_control_missing_file_uses_rules_defaults(self):
        c = self.ctl.load_control()
        self.assertEqual(c.get("schema_version"), "1.0")
        self.assertFalse(c["entries_enabled"])
        self.assertFalse(c["maintenance_mode"])

    def test_save_control_writes_json_and_audit_jsonl(self):
        c = self.ctl.load_control()
        c["entries_enabled"] = True
        c["maintenance_mode"] = False
        self.ctl.save_control(c, "unit-test-save")

        control_path = self.root / "control.json"
        self.assertTrue(control_path.exists())
        on_disk = json.loads(control_path.read_text(encoding="utf-8"))
        self.assertTrue(on_disk["entries_enabled"])
        self.assertEqual(on_disk.get("updated_by"), "cli")

        events_path = self.root / "paper" / "control-events.jsonl"
        self.assertTrue(events_path.exists())
        lines = events_path.read_text(encoding="utf-8").strip().splitlines()
        self.assertGreaterEqual(len(lines), 1)
        event = json.loads(lines[-1])
        self.assertEqual(event.get("reason"), "unit-test-save")
        self.assertTrue(event["control"]["entries_enabled"])

    def test_cmd_get_entries_enabled(self):
        c = self.ctl.load_control()
        c["entries_enabled"] = True
        self.ctl.save_control(c, "seed")

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = self.ctl.cmd_get("entries_enabled")
        self.assertEqual(rc, 0)
        self.assertEqual(buf.getvalue().strip(), "true")

    def test_cmd_get_maintenance_mode_false(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = self.ctl.cmd_get("maintenance_mode")
        self.assertEqual(rc, 0)
        self.assertEqual(buf.getvalue().strip(), "false")

    def test_disable_and_enable_entries(self):
        c = self.ctl.load_control()
        c["entries_enabled"] = True
        self.ctl.save_control(c, "seed-on")

        rc_off = self.ctl.cmd_disable_entries("unit-off")
        self.assertEqual(rc_off, 0)
        self.assertFalse(self.ctl.load_control()["entries_enabled"])

        rc_on = self.ctl.cmd_enable_entries("unit-on", None)
        self.assertEqual(rc_on, 0)
        loaded = self.ctl.load_control()
        self.assertTrue(loaded["entries_enabled"])
        self.assertFalse(loaded["maintenance_mode"])


if __name__ == "__main__":
    unittest.main()
