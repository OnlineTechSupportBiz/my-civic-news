# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Williams, AZ — CivicLive council agenda table.

Source: https://www.williamsaz.gov/government/meetings/city_council

Each row is ``November 12, 2026`` in the date cell followed by Agenda / Packet
/ Minutes file links under ``Williams City Council/YYYY Agenda and Minutes``.
The date comes from the cell, not the ``11.12.26`` filename. The agenda is the
document; the matching packet is carried as ``alt_url`` for oversized or
scanned agendas. Rows marked ``(No Meeting)`` and future rows with no files
are dropped.
"""
from __future__ import annotations

import logging
import re
import urllib.parse
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_LIST = "https://www.williamsaz.gov/government/meetings/city_council"
_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
_CELL_DATE = re.compile(r"([A-Z][a-z]+) (\d{1,2}), (\d{4})")
_HREF = re.compile(r'href="([^"]+\.pdf)"', re.I)
_NO_MEETING = re.compile(r"no meeting", re.I)
_MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], 1)}


class AzWilliamsAdapter(Adapter):
    platform = "williams"

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=150, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self.source_url or _LIST).text
        docs: dict[date, Document] = {}
        for row in _ROW.findall(page):
            text = re.sub(r"<[^>]+>", " ", row)
            if _NO_MEETING.search(text):
                continue
            stamp = _CELL_DATE.search(text)
            if not stamp:
                continue
            month = _MONTHS.get(stamp.group(1).lower())
            if month is None:
                continue
            try:
                meeting_date = date(int(stamp.group(3)), month, int(stamp.group(2)))
            except ValueError:
                continue
            if meeting_date < since.date() or meeting_date in docs:
                continue
            agenda = packet = None
            for href in _HREF.findall(row):
                name = urllib.parse.unquote(href).rsplit("/", 1)[-1].lower()
                if "packet" in name and agenda:
                    packet = packet or href
                elif "agenda" in name and not agenda:
                    agenda = href
                elif "packet" in name:
                    packet = packet or href
            if not agenda:
                continue
            docs[meeting_date] = Document(
                source_url=urllib.parse.urljoin(_LIST, agenda),
                alt_url=urllib.parse.urljoin(_LIST, packet) if packet else None,
                doc_type="agenda",
                body_name="City Council",
                meeting_date=meeting_date,
                title=f"City Council agenda {meeting_date:%m-%d-%Y}",
            )
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
