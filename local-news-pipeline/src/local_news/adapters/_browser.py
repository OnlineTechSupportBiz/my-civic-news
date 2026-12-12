# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Launch flags for the browser-backed adapters.

scrapling builds its own Chromium argument list and does *not* include ``--no-sandbox``.
A shared host where unprivileged user namespaces are disabled cannot start Chromium's
sandbox, so the launch dies before the page loads. ``browser_doctor.py`` passes the flag
itself, which is why a browser can pass that check and still fail inside an adapter.

Override without editing code with ``SCRAPLING_EXTRA_FLAGS``, space separated, for example
``SCRAPLING_EXTRA_FLAGS="--disable-gpu"``.
"""
from __future__ import annotations

import os

DEFAULT_FLAGS = ("--no-sandbox", "--disable-dev-shm-usage")


def browser_flags() -> list[str]:
    """Flags every scrapling launch should carry on this host."""
    raw = os.environ.get("SCRAPLING_EXTRA_FLAGS")
    if raw is None:
        return list(DEFAULT_FLAGS)
    return [flag for flag in raw.split() if flag]
