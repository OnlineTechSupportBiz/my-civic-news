# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Source hash: 64-bit mmh3 of (document bytes + source_url + meeting_date).

Prevents collisions where two different sources produce identical bytes
(e.g. empty agendas). Same source re-fetched => same hash => dedup works.
Stored as BIGINT UNSIGNED for visibility and future queries.
"""
from __future__ import annotations

from datetime import date

import mmh3


def source_hash(raw: bytes, source_url: str, meeting_date: date) -> int:
    payload = raw + b"\x00" + source_url.encode() + b"\x00" + meeting_date.isoformat().encode()
    # mmh3.hash64 with signed=False returns unsigned 64-bit int
    return mmh3.hash64(payload, signed=False)[0]
