#!/usr/bin/env python3
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path

import crypto_alpha_io as caio


class TestIo(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self._prev_root = os.environ.get("MT_ALPHA_ROOT")
        os.environ["MT_ALPHA_ROOT"] = str(self.root)

    def tearDown(self):
        if self._prev_root is None:
            os.environ.pop("MT_ALPHA_ROOT", None)
        else:
            os.environ["MT_ALPHA_ROOT"] = self._prev_root
        self._td.cleanup()

    def test_atomic_write_json_roundtrip(self):
        path = self.root / "nested" / "state.json"
        payload = {"schema_version": "1.0", "count": 3, "label": "test"}
        caio.atomic_write_json(path, payload)
        self.assertTrue(path.exists())
        loaded = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(loaded, payload)

    def test_with_file_lock_runs_fn_and_returns(self):
        lock = caio.locks_dir(self.root) / "unit.lock"
        seen = []

        def _fn():
            seen.append(1)
            return "ok"

        out = caio.with_file_lock(lock, _fn, timeout_s=2.0)
        self.assertEqual(out, "ok")
        self.assertEqual(seen, [1])

    def test_with_file_lock_serializes_concurrent_callers(self):
        lock = caio.locks_dir(self.root) / "serialize.lock"
        started = threading.Event()
        release = threading.Event()
        order = []

        def hold_lock() -> None:
            def _fn():
                started.set()
                release.wait(timeout=5)
                order.append("first")

            caio.with_file_lock(lock, _fn, timeout_s=5.0)

        holder = threading.Thread(target=hold_lock)
        holder.start()
        self.assertTrue(started.wait(timeout=2))

        waiter_done = threading.Event()

        def wait_for_lock() -> None:
            def _fn():
                order.append("second")

            caio.with_file_lock(lock, _fn, timeout_s=5.0)
            waiter_done.set()

        waiter = threading.Thread(target=wait_for_lock)
        waiter.start()
        time.sleep(0.15)
        self.assertEqual(order, [])
        release.set()
        holder.join(timeout=5)
        waiter_done.wait(timeout=5)
        self.assertEqual(order, ["first", "second"])

    def test_append_jsonl_locked_and_iter_from_offset(self):
        log_path = self.root / "paper" / "events.jsonl"
        lock_path = caio.locks_dir(self.root) / "events.lock"
        rows = [
            {"event_id": "e1", "n": 1},
            {"event_id": "e2", "n": 2},
        ]
        for row in rows:
            caio.append_jsonl_locked(log_path, row, lock_path)

        collected = list(caio.iter_jsonl_from_offset(log_path, 0))
        self.assertEqual(len(collected), 2)
        self.assertEqual(collected[0][1], rows[0])
        self.assertEqual(collected[1][1], rows[1])

        offset_after_first = collected[0][0] + len(json.dumps(rows[0], ensure_ascii=False) + "\n")
        tail = list(caio.iter_jsonl_from_offset(log_path, offset_after_first))
        self.assertEqual(len(tail), 1)
        self.assertEqual(tail[0][1], rows[1])

    def test_iter_jsonl_from_offset_skips_partial_trailing_line(self):
        path = self.root / "partial.jsonl"
        complete = json.dumps({"event_id": "ok", "x": 1}, ensure_ascii=False) + "\n"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(complete.encode("utf-8") + b'{"event_id": "bad"')

        out = list(caio.iter_jsonl_from_offset(path, 0))
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0][1]["event_id"], "ok")

        # Resume from end of file: partial line should not be yielded.
        out2 = list(caio.iter_jsonl_from_offset(path, path.stat().st_size))
        self.assertEqual(out2, [])


if __name__ == "__main__":
    unittest.main()
