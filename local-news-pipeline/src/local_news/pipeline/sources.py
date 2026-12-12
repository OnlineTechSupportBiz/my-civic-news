# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Harvest secondary source URLs from the original document WEB PAGE only.

The primary document link (the adapter's Document.source_url) may point at
an HTML page (e.g. Goodyear Destiny ``agenda.cfm?seq=...``) or a direct PDF
(e.g. Phoenix Legistar ViewReport). When it is an HTML page, fetch that page
and store the links it contains (agenda packets, minutes, item pages).
PDFs are not walked: URLs parsed out of a PDF body (namespace URIs, mailtos,
boilerplate) are not sources.
"""
from __future__ import annotations

import html as _html
import logging
import re
from urllib.parse import urljoin

log = logging.getLogger(__name__)

_HREF_RE = re.compile(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
_TRAILING = ".,;)]}'\""

# Direct-PDF / binary endpoints never count as a web page to walk.
_PDF_URL_HINTS = (".pdf", "viewreport.ashx", "downloadfilebytes", "documenttype=")


def _clean_url(u: str) -> str:
    return u.strip().rstrip(_TRAILING)


def _is_pdf_url(url: str) -> bool:
    return any(h in url.lower() for h in _PDF_URL_HINTS)


def extract_links_from_html(html: str, *, document_url: str | None = None) -> list[dict]:
    """Return [{url, kind, label}] from <a href> anchors in an HTML page."""
    seen: dict[str, dict] = {}
    for raw, inner in _HREF_RE.findall(html or ""):
        url = _html.unescape(_clean_url(raw))
        if document_url and not url.startswith(("http://", "https://")):
            url = urljoin(document_url, url)
        if not url or url.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        if document_url and url == document_url:
            continue
        if url.startswith("https://www.w3.org/"):  # badge link, not a source
            continue
        label = re.sub(r"<[^>]+>", "", inner).strip()[:200] or None
        kind = "report" if "viewreport" in url.lower() else "reference"
        if url not in seen:
            seen[url] = {"url": url, "kind": kind, "label": label}
    out = list(seen.values())
    out.sort(key=lambda x: (0 if x["kind"] == "report" else 1, x["url"]))
    return out


def harvest_webpage(ctx, *, article_id: int, url: str | None,
                    data: bytes | None = None) -> int:
    """GET the original-document URL; store its page links as source_urls.

    Skips direct-PDF URLs without fetching (saves re-downloading packets)
    and skips non-HTML responses. Returns the number of rows added.

    Chandler (DestinyHosted monthly board): the original-document page is a
    34k-row board listing with dozens of unrelated boards — harvesting it
    floods source_urls with noise. The user asked for the original document
    link only for that board.
    """
    from local_news.config import settings
    from local_news.db import SourceUrl

    if not url or _is_pdf_url(url):
        return 0
    # DestBoard-shaped boards crawl every meeting in the month, not the
    # one document. Keep the original link only.
    if "agenda_publish.cfm" in url:
        return 0
    return _store(ctx, article_id=article_id, url=url, label=None,
                  document_url=url, settings=settings, data=data)


def store_extra_sources(ctx, article_id: int, document) -> int:
    """Store the documents an adapter merged in behind the primary one.

    Some agendas are outlines whose items link to the staff reports. Those links
    are part of the record a reader should be able to open, so they are stored as
    reference sources after the primary document.
    """
    from local_news.db import SourceUrl

    urls = [u for u in (getattr(document, "extra_sources", None) or [])
            if u and u != document.source_url]
    if not urls:
        return 0
    try:
        with ctx.session_factory() as session:
            for pos, url in enumerate(dict.fromkeys(urls), start=1):
                session.merge(SourceUrl(article_id=article_id, url=url[:700],
                                        kind="report", position=pos))
            session.commit()
    except Exception:
        log.warning("extra sources failed for article %s", article_id, exc_info=True)
        return 0
    return len(urls)


def _store(ctx, *, article_id: int, url: str, label, document_url: str,

           settings, data: bytes | None = None) -> int:
    import httpx
    from local_news.db import SourceUrl

    if data is not None:
        # The pipeline already downloaded this document. A PDF/text body can
        # never yield links here, so bail out before spending a second fetch.
        if data[:5] == b"%PDF-" or data[:2] == b"PK":
            return 0
        page = data.decode("utf-8", errors="ignore")
        if "<a " not in page.lower():
            return 0
    else:
        try:
            resp = httpx.get(url, headers={"User-Agent": getattr(settings, "user_agent", "Mozilla/5.0")},
                             timeout=20, follow_redirects=True)
        except Exception:
            log.info("webpage harvest: fetch failed for %s", url[:120])
            return 0
        ctype = (resp.headers.get("content-type") or "").lower()
        if "text/html" not in ctype:
            return 0
        page = resp.text
    links = extract_links_from_html(page, document_url=document_url)
    if not links:
        return 0
    with ctx.session_factory() as session:
        for pos, link in enumerate(links, start=1):
            session.merge(
                SourceUrl(article_id=article_id, url=link["url"][:700],
                          kind=link["kind"], label=link["label"], position=pos)
            )
        session.commit()
    log.info("webpage harvest: stored %d source_urls for article %d from %s",
             len(links), article_id, url[:120])
    return len(links)
