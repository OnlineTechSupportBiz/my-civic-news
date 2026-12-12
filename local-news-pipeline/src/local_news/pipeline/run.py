# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Orchestration: ingest -> extract -> draft -> check -> store.

One city runs in order; cities run concurrently (threads here, Celery later).
One city's failure never blocks others.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timedelta

from local_news.pipeline.check import check, rewrite_if_needed
from local_news.pipeline.context import Ctx
from local_news.pipeline.draft import draft
from local_news.pipeline.extract import cleanup, extract
from local_news.pipeline.ingest import ingest
from local_news.pipeline.review import review
from local_news.pipeline.schemas import Document
from local_news.pipeline.store import store

log = logging.getLogger(__name__)

# A stalled provider call or dropped socket retries the whole document; a truth
# or readability failure is the reviewer's business, not a retry.
DOC_ATTEMPTS = 2

# Documents are independent, so several run at once. Two by default: the LLM
# proxy rejects overlapping calls past its in-flight budget (402).
DOC_WORKERS = max(1, int(os.getenv("DOC_WORKERS", "2")))


@dataclass
class CityResult:
    slug: str
    articles: int = 0
    failed_check: int = 0
    skipped_empty: int = 0
    skipped_oversize: int = 0
    error: str | None = None


def _process_document(ctx: Ctx, in_, result: CityResult, lock: threading.Lock) -> None:
    try:
        facts = d = cr = aid = None
        for attempt in range(DOC_ATTEMPTS):
            try:
                facts = extract(ctx, in_)
                if facts is None:
                    break
                d = draft(ctx, facts=facts, document=in_.document, in_=in_)
                raw_text = getattr(in_, "raw_text", "")
                d, cr = review(ctx, facts=facts, document=in_.document, draft=d,
                               raw_text=raw_text)
                if ctx.dry_run:
                    break
                aid = store(ctx, document=in_.document, source_hash=in_.source_hash,
                            draft=d, check=cr, data=getattr(in_, "raw_bytes", None))
                break
            except Exception as exc:
                if attempt + 1 >= DOC_ATTEMPTS:
                    raise
                # Transient stalls / dropped connections retry the whole
                # document rather than losing the article.
                log.warning("retrying document after %s: %s",
                            type(exc).__name__, str(exc)[:120])
                time.sleep(15.0 * (attempt + 1))
                facts = None  # re-extract from the document on retry
        with lock:
            if facts is None:
                if getattr(in_, "oversize", False):
                    result.skipped_oversize += 1
                else:
                    result.skipped_empty += 1
                return
            if ctx.dry_run:
                return
            if aid and cr.ok:
                result.articles += 1
                log.info("stored article %d %s", aid, in_.document.source_url)
            elif aid and not cr.ok:
                result.failed_check += 1
    except Exception as exc:
        log.exception("city stage failed %s", in_.document.source_url)
        with lock:
            result.failed_check += 1
            result.error = str(exc)[:500]
    finally:
        cleanup(in_)


def run_one_city(city, since: datetime, dry_run: bool = False) -> CityResult:
    from local_news.adapters.base import UnsupportedPlatformError

    ctx = Ctx(city=city, dry_run=dry_run)
    result = CityResult(slug=city.slug)
    lock = threading.Lock()
    try:
        items = ingest(ctx, since)  # generator: streams as each document lands
        with ThreadPoolExecutor(max_workers=DOC_WORKERS) as pool:
            futures = [pool.submit(_process_document, ctx, in_, result, lock)
                       for in_ in items]
            for fut in as_completed(futures):
                fut.result()
    except UnsupportedPlatformError:
        log.info("skip %s: platform not implemented yet", city.slug)
    except Exception as exc:
        log.exception("run_one_city failed %s", city.slug)
        result.error = str(exc)[:500]
    result.skipped_oversize += ctx.skipped_bytes
    return result


def run_cities(cities, since: datetime, workers: int = 8, dry_run: bool = False) -> list[CityResult]:
    results: list[CityResult] = []
    if workers <= 1 or len(cities) <= 1:
        for c in cities:
            results.append(run_one_city(c, since, dry_run=dry_run))
        return results
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(run_one_city, c, since, dry_run=dry_run): c for c in cities}
        for fut in as_completed(futs):
            results.append(fut.result())
    return results


def default_since() -> datetime:
    return datetime.now() - timedelta(days=7)
