#!/usr/bin/env python3
"""Atomic JSON, singleton process locks, and idempotent JSONL helpers."""
from __future__ import annotations

import fcntl
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, Optional, TypeVar

T = TypeVar("T")


def with_file_lock(lock_path: Path, fn: Callable[[], T], timeout_s: float = 5.0) -> T:
    """LOCK_EX|LOCK_NB with poll; on timeout raise TimeoutError (no write)."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_s
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"lock timeout: {lock_path}")
                time.sleep(0.05)
        return fn()
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def atomic_write_json(path: Path, obj: Any) -> None:
    """Write unique same-filesystem temp, flush+fsync, os.replace, fsync parent."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    data = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    with tmp.open("w") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    dir_fd = os.open(str(path.parent), os.O_DIRECTORY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def append_jsonl_locked(path: Path, row: Dict[str, Any], lock_path: Path) -> None:
    """Serialize append; flush+fsync complete line. row requires deterministic event_id."""

    def _append() -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(row, ensure_ascii=False) + "\n"
        with path.open("a") as f:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())

    with_file_lock(lock_path, _append, timeout_s=5.0)


def iter_jsonl_from_offset(path: Path, offset: int) -> Iterator[tuple[int, Dict[str, Any]]]:
    """Yield only complete JSON lines; leave trailing partial line for the next run."""
    if not path.exists():
        return
    pos = max(0, int(offset))
    with path.open("rb") as f:
        f.seek(pos)
        while True:
            start = f.tell()
            line = f.readline()
            if not line:
                break
            if not line.endswith(b"\n"):
                break
            try:
                row = json.loads(line.decode("utf-8"))
            except json.JSONDecodeError:
                break
            if isinstance(row, dict):
                yield start, row


def read_json(path: Path, default: Optional[Any] = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text())


def locks_dir(root: Path) -> Path:
    return root / "paper" / "locks"
