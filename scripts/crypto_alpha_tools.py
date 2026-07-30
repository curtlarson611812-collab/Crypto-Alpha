#!/usr/bin/env python3
"""Composer-facing math/sim tools. LLM must call these — never invent CPMM results."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from crypto_alpha_memory import main as mem_main

if __name__ == "__main__":
    argv = sys.argv[1:]
    alias = {"cpmm": "math-cpmm", "spread": "math-spread", "roundtrip": "math-roundtrip"}
    if argv and argv[0] in alias:
        argv = [alias[argv[0]]] + argv[1:]
    raise SystemExit(mem_main(argv or ["--help"]))
