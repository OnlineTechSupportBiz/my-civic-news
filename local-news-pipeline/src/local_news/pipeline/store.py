# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Store: insert draft into articles as needs_review / failed_check.

Never auto-publishes. Facts are deleted from Redis afterward.
"""
from __future__ import annotations

import logging
import re
import unicodedata
from datetime import datetime

from local_news.pipeline.check import CheckResult
from local_news.pipeline.context import Ctx
from local_news.pipeline.schemas import Draft, Document
from local_news.pipeline.sources import harvest_webpage, store_extra_sources

log = logging.getLogger(__name__)


def _slug(text: str) -> str:
    text = unicodedata.normalize("NFKC", text.lower())
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:160] or "untitled"


def store(
    ctx: Ctx,
    *,
    document: Document,
    source_hash: bytes,
    draft: Draft,
    check: CheckResult,
    data: bytes | None = None,
) -> int | None:
    from local_news.db import Article

    # nothing goes live unreviewed: the admin queue decides when a story publishes
    status = "needs_review" if check.ok else "failed_check"
    slug = _slug(f"{ctx.city.slug}-{document.meeting_date}-{draft.headline}")
    article_type = "recap" if document.doc_type == "minutes" else "preview"
    created = datetime.now()
    with ctx.session_factory() as session:
        try:
            article = Article(
                city_id=ctx.city.id,
                article_type=article_type,
                body_name=document.body_name[:120],
                meeting_date=document.meeting_date,
                source_hash=source_hash,
                slug=slug,
                headline=draft.headline[:200],
                summary=draft.summary[:400],
                body=draft.body,
                status=status,
                check_notes=check.notes or None,
                created_at=created,
                published_at=created if status == "published" else None,
            )
            # primary document first, then harvested reference URLs
            from local_news.db import SourceUrl

            primary = SourceUrl(article_id=None, url=document.source_url[:700],
                                kind="document", position=0)
            article.source_urls.append(primary)
            session.add(article)
            session.commit()
            article_id = article.id
        except Exception as exc:
            session.rollback()
            log.warning("store failed: %s", exc)
            return None
    ctx.facts.delete(source_hash)
    ctx.facts.mark_processed(source_hash)
    # harvest links from the original-document WEB PAGE (not the PDF body)
    try:
        harvest_webpage(ctx, article_id=article_id, url=document.source_url, data=data)
    except Exception:
        log.warning("harvest_webpage failed for article %s", article_id, exc_info=True)
    store_extra_sources(ctx, article_id, document)
    log.info("stored article %s status=%s", article_id, status)
    return article_id
