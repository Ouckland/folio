#!/usr/bin/env python3
"""CLI entry point for source-grounded graph question answering."""

import sys
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT))

from document_intelligence.reasoning_cli import main


if __name__ == "__main__":
    raise SystemExit(main())
