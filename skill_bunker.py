#!/usr/bin/env python3
"""Zero-install CLI launcher for skill-bunker (works straight from an unzipped GitHub archive without pip install)."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from agent_skills_bunker.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
