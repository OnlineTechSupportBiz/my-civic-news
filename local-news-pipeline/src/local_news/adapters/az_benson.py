# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Benson (CivicEngage AgendaCenter) adapter.

Source: https://www.bensonaz.gov/AgendaCenter
Links: /AgendaCenter/ViewFile/Agenda/_MMDDYYYY-NNN  (PDF packets)
Agenda/minutes files carry meeting date in the link text and in the
_AGENDA file id. Council meetings are Regular / Special / Worksession
(and Retreat). Executive/session-only and quorum notices are not agendas.

fetch(): the ViewFile URL renders the PDF bytes directly.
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


class AzBensonAdapter(Adapter):
    platform = "benson"

    # Benson meeting types that are council business (deterministic)
    COUNCIL = ("regular meeting", "special meeting", "worksession", "retreat")

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._list_url = (self.source_url or "https://www.bensonaz.gov/AgendaCenter").rstrip("/")

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=30, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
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
        for m in re.finditer(r'<a[^>]+href="(/AgendaCenter/ViewFile/Agenda/[^"]+)"[^>]*>([^<]+)</a>', page, re.I):
            href = html.unescape(m.group(1))
            label = html.unescape(m.group(2)).strip()
            # meeting date from the file id: _MMDDYYYY-NNN
            md = self._date_from_href(href)
            if md is None:
                continue
            low = label.lower()
            if not any(c in low for c in self.COUNCIL):
                continue
            # need a real packet PDF, not an html rendering
            if "?html=true" in href:
                continue
            out.append((href, label, md))
        # dedupe by date, keeping the longest filename variant (amended>plain often newest text)
        seen: dict[tuple, tuple] = {}
        for href, label, md in out:
            key = (md, href.split("/")[-1].split("-")[0])
            if key not in seen:
                seen[key] = (href, label, md)
        return list(seen.values())

    @staticmethod
    def _date_from_href(href: str) -> date | None:
        m = re.search(r"_(\d{2})(\d{2})(\d{4})-\d+", href)
        if not m:
            return None
        month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return date(year, month, day)
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content

    def meeting_date_from_title(self, title: str) -> date | None:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", title)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return None
