# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Scottsdale static-agenda-list adapter.

source_url is the agenda-list page, e.g.
https://www.scottsdaleaz.gov/council/meeting-information/agendas-minutes
Documents are the direct PDF agenda packets linked from the list, with
filenames carrying the meeting date (MM-DD-26-...agenda.pdf).

fetch() returns the PDF bytes directly (the source_url IS the PDF).
"""
from __future__ import annotations

import html
import logging
import re
import urllib.parse
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

# Skipped folders (everything that isn't a council agenda packet).
SKIP_SEGMENTS = (
    "transcripts", "community-meeting", "archives", "planning",
)


class AzScottsdaleAdapter(Adapter):
    platform = "scottsdale"

    COUNCIL = ("regular", "work-study", "special", "joint")

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._list_url = self.source_url.rstrip("/")
        self._host = "/".join(self._list_url.split("/")[:3])

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=30, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        """Council agenda packets newer than `since` from the list page."""
        resp = self._get(self._list_url)
        entries = self._parse_list(resp.text)
        docs: list[Document] = []
        for href, label, md in entries:
            if md < since.date():
                continue
            full = urllib.parse.urljoin(self._list_url, href)
            docs.append(
                Document(
                    source_url=full,
                    doc_type="agenda",
                    body_name="City Council",
                    meeting_date=md,
                    title=label.strip(),
                )
            )
        return docs

    def _parse_list(self, page: str) -> list[tuple[str, str, date]]:
        out: list[tuple[str, str, date]] = []
        for m in re.finditer(r'<a[^>]+href="([^"]+\.pdf[^"]*)"[^>]*>([^<]+)</a>', page, re.I):
            href = html.unescape(m.group(1))
            label = html.unescape(m.group(2)).strip()
            if any(seg in href.lower() for seg in SKIP_SEGMENTS):
                continue
            fname = urllib.parse.unquote(urllib.parse.urlparse(href).path.rsplit("/", 1)[-1])
            if "cancellation" in fname.lower() or "transcript" in fname.lower():
                continue
            md = self._date_from_name(fname)
            if md is None:
                continue
            if not any(c in fname.lower() for c in self.COUNCIL):
                continue
            out.append((href, label, md))
        return out

    @staticmethod
    def _date_from_name(fname: str) -> date | None:
        m = re.search(r"(\d{1,2})-(\d{1,2})-(\d{2})-", fname)
        if not m:
            return None
        month, day, yy = int(m.group(1)), int(m.group(2)), int(m.group(3))
        year = 2000 + yy if yy < 80 else 1900 + yy
        try:
            return date(year, month, day)
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        resp = self._get(document.source_url)
        return resp.content

    def meeting_date_from_title(self, title: str) -> date | None:
        return self._date_from_name(title.replace(" ", "-"))
