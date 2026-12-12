# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Ingest: list documents, download to temp, hash, skip if seen.

Streamed: yields each Ingested item as it downloads so processing can
start immediately (throttled by run.py's worker count and
requests_per_second), instead of bulk-downloading the whole city first.

Payload per document: {source_url, doc_type, body_name, meeting_date}.
Updates cities.last_checked_at / last_new_doc_at. Logs 'empty' when nothing new.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Iterator

from local_news.adapters.base import get_adapter
from local_news.config import settings
from local_news.pipeline.context import Ctx, log_run
from local_news.pipeline.dates import correct_meeting_date
from local_news.pipeline.hashing import source_hash as hash_source
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)


@dataclass
class Ingested:
    document: Document
    source_hash: bytes
    temp_path: Path


def ingest(ctx: Ctx, since: datetime) -> Iterator[Ingested]:
    """Generator: download + hash + yield one Ingested per download.

    Consumers process each item as it arrives; downloads then happen
    per-document as needed, so no bulk-download wait before first article.
    """
    started = datetime.now()
    started_wall = time.time()
    city = ctx.city
    adapter = get_adapter(city.platform, city.source_url)
    docs = adapter.list_new_documents(since)
    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    listed = len(docs)
    _last_fetch_wall = 0.0  # rate limiting happens in the consumer via size/sleep
    # Municipal hosts serve packets at ~200 KB/s, so a 27 MB packet takes two
    # minutes. Fetch a few ahead on threads and hand documents over in
    # COMPLETION order — waiting for the head of the list would stall behind the
    # slowest packet. The window bounds how many files sit in memory (27 MB ea).
    workers = max(1, settings.prefetch_documents)
    pool = ThreadPoolExecutor(max_workers=workers)
    rest = iter(docs)
    pending: dict = {}

    def _submit_next() -> None:
        nxt = next(rest, None)
        if nxt is not None:
            pending[pool.submit(adapter.fetch, nxt)] = nxt

    for _ in range(workers * 2):
        _submit_next()
    while pending:
        for fut in as_completed(list(pending)):
            doc = pending.pop(fut, None)
            if doc is None:
                continue
            _submit_next()
            try:
                raw = fut.result()
            except Exception as exc:  # per-document failure never blocks the city
                log.warning("fetch failed %s: %s", doc.source_url, exc)
                continue
            # Adapters guess the year when a portal prints "Dec 15" without one. The
            # document states its own date, so settle it here, before the hash is taken
            # and before anything is stored.
            fixed = correct_meeting_date(doc.meeting_date, raw)
            # Some portals stamp a row with the upload time rather than the document's
            # own date, and an upload can follow by days. An adapter that knows where
            # the document states its date returns it here, still before the hash.
            stated = adapter.document_date(raw, doc.meeting_date)
            if stated and stated != fixed:
                log.info("ingest %s: meeting date %s -> %s from the document's own date",
                         doc.source_url, fixed, stated)
                fixed = stated
            if fixed != doc.meeting_date:
                log.info("ingest %s: meeting date %s -> %s from the document",
                         doc.source_url, doc.meeting_date, fixed)
                doc = doc.model_copy(update={"meeting_date": fixed})
            if len(raw) > settings.max_doc_bytes:
                # A packet can blow past MAX_DOC_BYTES (Chino Valley has a 256 MB
                # one). Prefer the meeting's own short agenda file when the
                # platform publishes one, and only then respect the cap hard.
                alt = getattr(doc, "alt_url", None)
                swapped = False
                if alt:
                    try:
                        small_doc = doc.model_copy(update={"source_url": alt, "alt_url": None})
                        small = adapter.fetch(small_doc)
                        if len(small) <= settings.max_doc_bytes:
                            log.info("ingest %s: %d bytes over %d, using the "
                                     "agenda file instead", doc.source_url,
                                     len(raw), settings.max_doc_bytes)
                            doc, raw, swapped = small_doc, small, True
                    except Exception as exc:
                        log.warning("ingest %s: agenda fallback failed: %s",
                                    alt, exc)
                if not swapped:
                    # Respect MAX_DOC_BYTES hard: mark it processed so the next
                    # run does not spend another 250 MB download on the same file.
                    log.warning("doc too large %s (%d bytes > %d), skipped and "
                                "marked processed", doc.source_url, len(raw),
                                settings.max_doc_bytes)
                    ctx.skipped_bytes += 1
                    ctx.facts.mark_processed(hash_source(
                        raw, doc.source_url, doc.meeting_date))
                    continue
            source_hash = hash_source(raw, doc.source_url, doc.meeting_date)
            if ctx.facts.is_processed(source_hash):
                continue
            if ctx.facts.is_article_stored(source_hash, city.id):
                continue
            # write to temp
            suffix = ".pdf" if raw[:5] == b"%PDF-" else ".txt"
            path = settings.temp_dir / (hex(source_hash) + suffix)
            path.write_bytes(raw)
            # keep the bytes so store() can hand them to the link harvester
            # instead of re-downloading the document
            count += 1
            if not ctx.dry_run:
                with ctx.session_factory() as session:
                    from local_news.db import City as CityModel

                    row = session.get(CityModel, city.id)
                    if row:
                        row.last_new_doc_at = datetime.now()
                        session.commit()
            in_ = Ingested(document=doc, source_hash=source_hash, temp_path=path)
            in_.raw_bytes = raw
            yield in_
            # per-domain rate limit between fetches
            elapsed = time.time() - started_wall
            wait = 1.0 / max(settings.requests_per_second, 0.01) - elapsed
            if wait > 0:
                time.sleep(min(wait, 2.0))
            started_wall = time.time()
    pool.shutdown(wait=False, cancel_futures=True)
    if not ctx.dry_run:
        with ctx.session_factory() as session:
            from local_news.db import City as CityModel

            row = session.get(CityModel, city.id)
            if row:
                row.last_checked_at = datetime.now()
                session.commit()
        log_run(city.id, "ingest", "ok" if count else "empty", started)
    log.info("ingest %s: %d new of %d listed", city.slug, count, listed)
