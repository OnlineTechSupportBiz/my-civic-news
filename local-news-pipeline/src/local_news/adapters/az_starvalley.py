# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Star Valley, AZ — WordPress uploads on the agenda and minutes page.

Source: https://starvalleyaz.com/town-hall/agenda-and-minutes/

Rows are plain ``wp-content/uploads/YYYY/MM/MMDDYY-Council-Agenda.pdf`` links
with the link text carrying a clean ``MM/DD/YYYY`` date ("Agenda 11/17/26").
The text date wins; the file name is the fallback. Executive-session and
"Updated" copies share a date with the regular agenda, so the plain agenda is
preferred and an updated one replaces a plain one.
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

_LIST = "https://starvalleyaz.com/town-hall/agenda-and-minutes/"
_ROW = re.compile(r'href="([^"]*wp-content/uploads/[^"]*\.pdf)"[^>]*>([^<]{2,80})<', re.I)
_TEXT_DATE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{2,4})")
_FILE_DATE = re.compile(r"/(\d{2})(\d{2})(\d{2})-[^/]*\.pdf$", re.I)


class AzStarValleyAdapter(Adapter):
    platform = "star-valley"

    def _get(self, url: str, timeout: int = 150) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self.source_url or _LIST).text
        docs: dict[date, Document] = {}
        ranks: dict[date, int] = {}
        seen: set[str] = set()
        for href, label in _ROW.findall(page):
            url = urllib.parse.unquote(href).strip()
            if url in seen:
                continue
            seen.add(url)
            title = re.sub(r"\s+", " ", label).strip()
            lowered = title.lower()
            if "agenda" not in lowered or "minutes" in lowered:
                continue
            meeting_date = self._date(title, url)
            if meeting_date is None or meeting_date < since.date():
                continue
            rank = 2 if re.search(r"updated|revised|corrected", url, re.I) else (
                1 if "executive" not in url.lower() else 0)
            if ranks.get(meeting_date, -1) >= rank:
                continue
            ranks[meeting_date] = rank
            docs[meeting_date] = Document(
                source_url=url if url.startswith("http")
                else f"https://starvalleyaz.com/{url.lstrip('/')}",
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=title,
            )
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    @staticmethod
    def _date(label: str, url: str):
        for pattern, text in ((_TEXT_DATE, label), (_FILE_DATE, url)):
            match = pattern.search(text)
            if not match:
                continue
            month, day, year = (int(g) for g in match.groups())
            if year < 100:
                year += 2000
            try:
                return date(year, month, day)
            except ValueError:
                continue
        return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
