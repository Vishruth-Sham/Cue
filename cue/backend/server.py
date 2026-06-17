#!/usr/bin/env python3
"""Compatibility launcher for the Cue backend."""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
  sys.path.insert(0, str(ROOT))

from backend.main import app, main


if __name__ == "__main__":
  main()
