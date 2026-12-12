# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Process the first N Mesa documents only, so a fix can be eyeballed before a full run.

Usage: .venv/bin/python tools/mesa_sample.py 10
Articles are stored as needs_review, exactly as a normal run leaves them.
"""
from __future__ import annotations

import itertools
import re
import sys
import threading
from datetime import date, datetime

import httpx
from sqlalchemy import text

from local_news.cli import _load_cities
from local_news.config import settings
from local_news.db import get_engine
from local_news.pipeline.ingest import ingest
from local_news.pipeline.run import CityResult, Ctx, _process_document

WANTED = int(sys.argv[1]) if len(sys.argv) > 1 else 10
SINCE = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date(2026, 8, 1)


def attachment_name(url: str) -> str:
    if "/meetings/" in url:
        return url.split("/")[-1][:34]
    found = re.search(r"matter=(\d+)", url)
    if not found:
        return "?"
    matter_id = found.group(1)
    try:
        rows = httpx.get(
            f"https://webapi.legistar.com/v1/mesa/Matters/{matter_id}/Attachments",
            headers={"User-Agent": settings.user_agent, "Accept": "application/json"},
            timeout=30,
        ).json()
    except httpx.HTTPError:
        return "?"
    key = url.split("/attachments/")[-1].split("?")[0]
    for row in rows:
        if key in (row.get("MatterAttachmentHyperlink") or ""):
            return f"{row.get('MatterAttachmentName')}"
    return "?"


def main() -> int:
    city = _load_cities(["mesa"], False)[0]
    ctx = Ctx(city=city, dry_run=False)
    result = CityResult(slug=city.slug)
    lock = threading.Lock()
    shown = []

    def watch(document):
        print(f"  queued {document.meeting_date} {document.title[:50]!r}", flush=True)
        shown.append(document)

    items = list(itertools.islice(ingest(ctx, datetime.combine(SINCE, datetime.min.time())), WANTED))
    print(f"processing {len(items)} of the listed documents", flush=True)
    # One document at a time: the public Legistar host is shared and slow.
    for in_ in items:
        _process_document(ctx, in_, result, lock)

    engine = get_engine()
    print("\n--- results ---")
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """SELECT a.id, a.meeting_date, a.status, LEFT(a.headline, 60) h, u.url
                   FROM articles a JOIN source_urls u ON u.article_id=a.id AND u.position=0
                   WHERE a.city_id=:c ORDER BY a.id DESC LIMIT :n"""
            ),
            {"c": city.id, "n": len(items)},
        ).fetchall()
    for aid, meeting_date, status, headline, url in reversed(rows):
        name = attachment_name(url)
        print(f"{aid}  {meeting_date}  {status:<12} doc={name:<22} {headline}")
    print(f"\nstored={result.articles} failed_check={result.failed_check} "
          f"skipped_empty={result.skipped_empty} error={result.error or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
