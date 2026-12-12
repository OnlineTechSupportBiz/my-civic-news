# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Fredonia, AZ — CivicPlus ``/files`` uploads on the council-meeting page.

Source: https://www.fredoniaaz.gov/council-meeting

The clerk posts agendas and minutes in one flat list of ``/files/<hash>/<name>.pdf``
links. Names carry the meeting date either as URL-encoded prose
(``September+29%2C+2026+Town+Council+Meeting+Agenda``) or as dotted digits
(``Town+Council+Meeting+Agenda+09.16.2025``), and one 2026 file mistypes the
year as five digits. Only names holding ``agenda`` are kept, so minutes and
machine-named scans (``noreply@gmail.com_20250929_170217.pdf``) fall out.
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

_LIST = "https://www.fredoniaaz.gov/council-meeting"
_ROW = re.compile(r'href="(/files/[^"]+?\.pdf)"', re.I)
_MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], 1)}
_PROSE = re.compile(r"([A-Za-z]{3,9})[+\s]*(\d{1,2})[+,\s]*(\d{4,5})")
_DOTTED = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")


class AzFredoniaAdapter(Adapter):
    platform = "fredonia"

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=120, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self.source_url or _LIST).text
        docs: dict[date, Document] = {}
        for href in _ROW.findall(page):
            name = urllib.parse.unquote(html.unescape(href)).rsplit("/", 1)[-1]
            if "agenda" not in name.lower():
                continue
            meeting_date = self._date(name)
            if meeting_date is None or meeting_date < since.date():
                continue
            docs.setdefault(meeting_date, Document(
                source_url=urllib.parse.urljoin(_LIST, href),
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=f"Town Council agenda {meeting_date:%m-%d-%Y}",
            ))
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    @staticmethod
    def _date(name: str):
        dotted = _DOTTED.search(name)
        if dotted:
            month, day, year = (int(g) for g in dotted.groups())
        else:
            prose = _PROSE.search(name)
            if not prose:
                return None
            month = _MONTHS.get(prose.group(1).lower()[:9], 0)
            day = int(prose.group(2))
            year = int(prose.group(3)[-4:])
        try:
            return date(year, month, day)
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
