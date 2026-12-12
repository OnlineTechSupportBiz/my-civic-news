# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Jerome, AZ — Municode Meetings microsite.

Source: https://jerome-az.municodemeetings.com/meetings3

Server-rendered rows carry a date cell (``10/13/2026 - 7:00pm``), a label
(``Regular Council Meeting - Amended 10/12/26``) and a direct
``mccmeetings.blob.core.usgovcloudapi.net`` PDF for the agenda. Boards
(Planning & Zoning, Design Review) are dropped by matching only labels
containing ``council meeting``. Amended copies outrank the plain row for the
same date, and cancelled rows are kept because the cancellation itself is the
news.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_BASE = "https://jerome-az.municodemeetings.com"
_LIST = f"{_BASE}/meetings3"
_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
_CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_PDF = re.compile(r'href="(https://mccmeetings\.blob\.core\.usgovcloudapi\.net/[^"]+\.pdf)"')
_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})")


class AzJeromeAdapter(Adapter):
    platform = "jerome"

    def _get(self, url: str, timeout: int = 120) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        until = date.today() + timedelta(days=60)
        params = {
            "date_filter[value][month]": since.month,
            "date_filter[value][day]": since.day,
            "date_filter[value][year]": since.year,
            "date_filter_1[value][month]": until.month,
            "date_filter_1[value][day]": until.day,
            "date_filter_1[value][year]": until.year,
        }
        page = self._get(_LIST + "?" + urlencode(params)).text
        picked: dict[date, tuple[int, Document]] = {}
        for row in _ROW.findall(page):
            cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
                     for c in _CELL.findall(row)]
            if len(cells) < 2:
                continue
            label = cells[1]
            if "council meeting" not in label.lower():
                continue
            found = _PDF.search(row)
            match = _DATE.match(cells[0])
            if not found or not match:
                continue
            try:
                meeting_date = date(int(match.group(3)), int(match.group(1)),
                                    int(match.group(2)))
            except ValueError:
                continue
            if meeting_date < since.date():
                continue
            rank = 1 if re.search(r"amended|revised", label, re.I) else 0
            current = picked.get(meeting_date)
            if current is not None and rank < current[0]:
                continue
            picked[meeting_date] = (rank, Document(
                source_url=found.group(1),
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=label,
            ))
        docs = [doc for _, doc in picked.values()]
        docs.sort(key=lambda d: d.meeting_date, reverse=True)
        return docs

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url, timeout=180).content
