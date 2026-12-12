# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Gila Bend, AZ — CivicEngage AgendaCenter.

Source: https://www.gilabendaz.org/AgendaCenter

The centre stacks one ``<h2>`` section per body (Board of Adjustment, Council
Action Minutes, Council Meeting Agendas, Historic Preservation Commission, …).
Only the *Council Meeting Agendas* section is council business; minutes
sections are dropped. Rows there hold ``/AgendaCenter/ViewFile/Agenda/_MMDDYYYY-NNN``
with the meeting date in the file id, and the ViewFile URL serves the PDF
bytes directly.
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

_LIST = "https://www.gilabendaz.org/AgendaCenter"
_SECTION = re.compile(r"<h2[^>]*>(.*?)</h2>", re.S)
_ROW = re.compile(r'href="(/AgendaCenter/ViewFile/Agenda/_(\d{2})(\d{2})(\d{4})-\d+)"', re.I)


class AzGilabendAdapter(Adapter):
    platform = "gila-bend"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url or _LIST)
        self._list_url = (source_url or _LIST).rstrip("/")

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=90, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self._list_url).text
        section = self._council_section(page)
        docs: dict[date, Document] = {}
        for href, month, day, year in _ROW.findall(section):
            try:
                meeting_date = date(int(year), int(month), int(day))
            except ValueError:
                continue
            if meeting_date < since.date() or meeting_date in docs:
                continue
            docs[meeting_date] = Document(
                source_url=urllib.parse.urljoin(self._list_url + "/", href),
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=f"Town Council agenda {meeting_date:%m-%d-%Y}",
            )
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    @staticmethod
    def _council_section(page: str) -> str:
        """Slice from the council heading to the next ``<h2>``."""
        headings = list(_SECTION.finditer(page))
        for index, heading in enumerate(headings):
            if "council meeting agenda" not in heading.group(1).lower():
                continue
            end = (headings[index + 1].start() if index + 1 < len(headings)
                   else len(page))
            return page[heading.end():end]
        log.warning("%s: council section not found", _LIST)
        return ""

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
