# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Nogales, AZ — Granicus publisher, view_id=1.

Rows are the usual Granicus list (``Mayor and City Council`` body, date, agenda
links); packets sit on CloudFront. ``view_id=1`` also carries every advisory
board, so the council filter matters: only rows whose name holds ``city
council`` survive.

Two Nogales quirks on top of the inherited Queen Creek plumbing:

* ``AgendaViewer.php`` here redirects to a plain **HTML** attachment
  (``granicus_production_attachments.s3.amazonaws.com/...html``), not a PDF, so
  the base ``fetch()`` raises on the 302. ``fetch()`` below follows the redirect
  itself and strips the tags when the target is HTML.
* Most rows publish a CloudFront packet PDF, so the listing prefers that as the
  cited document and keeps ``AgendaViewer`` only as the fallback.
"""
from __future__ import annotations

import html
import re
import urllib.parse
from datetime import datetime

import httpx

from local_news.adapters.az_queencreek import AzQueenCreekAdapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

_TAGS = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
_ANY = re.compile(r"<[^>]+>")


def _strip_tags(page: str) -> str:
    text = _TAGS.sub(" ", page)
    text = _ANY.sub("\n", text)
    text = html.unescape(text).replace("\xa0", " ")
    return re.sub(r"\n{2,}", "\n", text)


class AzNogalesAdapter(AzQueenCreekAdapter):
    platform = "nogales"

    def _is_council(self, name: str) -> bool:
        low = name.lower()
        if "cancellation" in low or "cancel" in low or "executive session" in low:
            return False
        return "city council" in low

    def list_new_documents(self, since: datetime) -> list[Document]:
        docs = super().list_new_documents(since)
        if not docs:
            return docs
        rows = self._parse_list(self._get(self._base).text)
        packet_by_clip = {}
        for _name, _md, agenda_href, packet_href in rows:
            if agenda_href and packet_href:
                packet_by_clip[agenda_href] = packet_href
        for doc in docs:
            for agenda_href, packet_href in packet_by_clip.items():
                if doc.source_url.endswith(agenda_href.split("?")[-1]):
                    # The AgendaViewer link IS the short agenda; the packet is the
                    # long document. Cite the packet and keep the agenda as the
                    # page-cap fallback so big packets are not skipped.
                    doc.source_url = urllib.parse.urljoin(self._base, packet_href)
                    doc.alt_url = urllib.parse.urljoin(self._base, agenda_href)
                    break
        return docs

    def fetch(self, document: Document) -> bytes:
        url = document.source_url
        headers = {"User-Agent": settings.user_agent}
        if "cloudfront.net" in url or url.lower().endswith(".pdf"):
            resp = httpx.get(url, headers=headers, timeout=90, verify=False)
            resp.raise_for_status()
            return resp.content
        resp = httpx.get(url, headers=headers, timeout=60, follow_redirects=False)
        loc = resp.headers.get("Location", "")
        if resp.status_code in (301, 302, 303, 307, 308) and loc:
            target = urllib.parse.urljoin(url, loc)
            got = httpx.get(target, headers=headers, timeout=90, verify=False)
            got.raise_for_status()
            if got.content[:5] == b"%PDF-":
                return got.content
            return _strip_tags(got.text).encode()
        resp.raise_for_status()
        if resp.content[:5] == b"%PDF-":
            return resp.content
        return _strip_tags(resp.text).encode()
