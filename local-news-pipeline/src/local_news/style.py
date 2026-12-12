# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Style guide + city style notes loading."""
from __future__ import annotations

from pathlib import Path

_STYLE_PATH = Path(__file__).resolve().parents[2] / "config" / "style_guide.md"  # user's Community Anchor voice


def load_style_guide() -> str:
    try:
        return _STYLE_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""
