# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Forget specific documents so the pipeline processes them again.

The hash needs the source bytes, so this lists the city's documents first and only clears
the dates you name:

    .venv/bin/python tools/clear_hashes.py --city bisbee --since 2026-06-01 \
        --dates 2026-10-06,2026-09-15

Works on whichever cache backend is live (Redis, or the SQLite fallback used on hosts
without Redis). Clearing the processed hash is enough to reprocess; the UNIQUE
(city_id, source_hash) key still blocks a duplicate article, so delete that article row as
well when you want the story rewritten in place.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime
from pathlib import Path

import httpx
import yaml

from local_news.adapters.base import get_adapter
from local_news.config import settings
from local_news.pipeline.hashing import source_hash
from local_news.pipeline.redis_store import PROCESSED_SET, get_redis

CITIES = Path(__file__).resolve().parents[1] / "config" / "cities.yaml"


def city_entry(slug: str) -> dict:
    data = yaml.safe_load(CITIES.read_text(encoding="utf-8")) or []
    rows = data.get("cities", []) if isinstance(data, dict) else data
    for row in rows:
        if row.get("slug") == slug:
            return row
    raise SystemExit(f"{slug} is not in config/cities.yaml")


def main() -> int:
    parser = argparse.ArgumentParser(description="Clear processed hashes for named meetings")
    parser.add_argument("--city", required=True, help="city slug from config/cities.yaml")
    parser.add_argument("--since", required=True, help="ISO date the listing starts from")
    parser.add_argument("--dates", required=True, help="comma separated YYYY-MM-DD meeting dates")
    args = parser.parse_args()

    wanted = {date.fromisoformat(d.strip()) for d in args.dates.split(",") if d.strip()}
    row = city_entry(args.city)
    adapter = get_adapter(row.get("platform"), row.get("source_url"))
    if adapter is None:
        raise SystemExit(f"no adapter for platform {row.get('platform')!r}")

    docs = [d for d in adapter.list_new_documents(datetime.fromisoformat(args.since))
            if d.meeting_date in wanted]
    missing = wanted - {d.meeting_date for d in docs}
    if missing:
        print("not listed (wrong date or outside the lookback):",
              ", ".join(sorted(str(d) for d in missing)))

    cache = get_redis()
    print("cache backend:", type(cache).__name__)
    for doc in docs:
        raw = httpx.get(
            doc.source_url, timeout=240, headers={"User-Agent": settings.user_agent}
        ).content
        key = hex(source_hash(raw, doc.source_url, doc.meeting_date))
        cleared = cache.srem(PROCESSED_SET, key)
        dropped = int(cache.delete(f"text:{key}") or 0) if hasattr(cache, "delete") else 0
        print(f"{doc.meeting_date} {key[:18]}.. cleared={cleared} cache_dropped={dropped}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
