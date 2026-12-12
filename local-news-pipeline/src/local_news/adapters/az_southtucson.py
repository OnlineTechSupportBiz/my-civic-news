# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""South Tucson, AZ — Drupal meetings list.

Source: https://www.southtucsonaz.gov/meetings/recent?page=N

Rows pair a date cell (``Nov 3, 2026 | 6pm - 8pm``) with the notice title and a
``/media/<id>`` PDF. Keep rows naming the city council or a regular meeting and
drop Planning & Zoning hearings; cancellation notices are kept because the
cancellation is the news. Paginate ``?page=N`` until a page's dates fall behind
``since``.
"""
from __future__ import annotations

import html
import logging
import re
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_LIST = "https://www.southtucsonaz.gov/meetings/recent"
_MAX_PAGES = 12
_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
_ROW_DATE = re.compile(r"([A-Z][a-z]{2}) (\d{1,2}), (\d{4})")
_MEDIA = re.compile(r'href="(/media/\d+)"')
_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
     "nov", "dec"], 1)}


class AzSouthTucsonAdapter(Adapter):
    platform = "south-tucson"

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=120, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        docs: dict[date, Document] = {}
        for page_no in range(_MAX_PAGES):
            page = self._get(f"{self.source_url or _LIST}?page={page_no}").text
            stale = 0
            for row in _ROW.findall(page):
                cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
                         for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
                if len(cells) < 2:
                    continue
                stamp = _ROW_DATE.search(cells[0])
                title = html.unescape(cells[1])
                media = _MEDIA.search(row)
                if not stamp or not media:
                    continue
                lowered = title.lower()
                if "council" not in lowered and "regular meeting" not in lowered:
                    continue
                try:
                    meeting_date = date(int(stamp.group(3)),
                                        _MONTHS[stamp.group(1).lower()],
                                        int(stamp.group(2)))
                except (KeyError, ValueError):
                    continue
                if meeting_date < since.date():
                    stale += 1
                    continue
                docs.setdefault(meeting_date, Document(
                    source_url=f"https://www.southtucsonaz.gov{media.group(1)}",
                    doc_type="agenda",
                    body_name="City Council",
                    meeting_date=meeting_date,
                    title=title[:200],
                ))
            if stale and not docs and page_no >= _MAX_PAGES - 1:
                break
            if stale > len(_ROW.findall(page)) // 2:
                break
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
