#!/usr/bin/env python3
# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Correct one stored article's meeting_date.

    .venv/bin/python tools/fix_article_date.py <article-id> <YYYY-MM-DD> [--dry-run]

The slug is `{city}-{meeting_date}-{headline}` and the dedupe hash covers the meeting date,
so both are rewritten with the row: without that, the corrected document hashes fresh and the
next run stores a duplicate. The processed-hash set is moved to the new hash for the same
reason. Prints the old and new URL paths; purge the frontend page cache for the old slug.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from sqlalchemy import text  # noqa: E402

from local_news.adapters.base import get_adapter  # noqa: E402
from local_news.db import get_engine  # noqa: E402
from local_news.pipeline.hashing import source_hash as hash_source  # noqa: E402
from local_news.pipeline.redis_store import PROCESSED_SET, get_redis  # noqa: E402
from local_news.pipeline.schemas import Document  # noqa: E402
from local_news.pipeline.store import _slug  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("article_id", type=int)
    ap.add_argument("new_date", type=date.fromisoformat)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    engine = get_engine()
    with engine.begin() as conn:
        row = conn.execute(
            text(
                "SELECT a.id, a.headline, a.meeting_date, a.source_hash, a.slug,"
                "       c.slug AS city_slug, c.platform, c.source_url,"
                "       (SELECT url FROM source_urls s WHERE s.article_id = a.id"
                "        ORDER BY s.position LIMIT 1) AS doc_url"
                "  FROM articles a JOIN cities c ON c.id = a.city_id WHERE a.id = :id"
            ),
            {"id": args.article_id},
        ).mappings().first()
    if row is None:
        print(f"article {args.article_id} not found")
        return 1
    if row["meeting_date"] == args.new_date:
        print("already correct")
        return 0

    adapter = get_adapter(row["platform"], row["source_url"])
    document = Document(source_url=row["doc_url"], doc_type="agenda", body_name="",
                        meeting_date=row["meeting_date"], title="")
    raw = adapter.fetch(document)
    old_hash = hash_source(raw, row["doc_url"], row["meeting_date"])
    new_hash = hash_source(raw, row["doc_url"], args.new_date)
    new_slug = _slug(f"{row['city_slug']}-{args.new_date}-{row['headline']}")

    print(f"article     {row['id']}")
    print(f"date        {row['meeting_date']} -> {args.new_date}")
    print(f"slug        {row['slug']}\n         -> {new_slug}")
    print(f"hash        {old_hash} -> {new_hash} (stored {row['source_hash']})")
    if old_hash != row["source_hash"]:
        print("  note: the document bytes hash differently from the stored row; keeping the"
              " stored hash as the one to replace")
    if args.dry_run:
        return 0

    with engine.begin() as conn:
        conn.execute(
            text("UPDATE articles SET meeting_date = :d, slug = :s, source_hash = :h"
                 " WHERE id = :id"),
            {"d": args.new_date, "s": new_slug, "h": new_hash, "id": args.article_id},
        )

    cache = get_redis()
    for old in {row["source_hash"], old_hash}:
        try:
            cache.srem(PROCESSED_SET, hex(old))
        except Exception as exc:  # noqa: BLE001
            print(f"  cache srem {hex(old)} failed: {exc}")
    cache.sadd(PROCESSED_SET, hex(new_hash))
    print("updated; purge the frontend cache for the old slug")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
