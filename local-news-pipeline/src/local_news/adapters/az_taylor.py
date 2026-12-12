# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Taylor, AZ — WordPress council agenda page.

Source: https://www.tayloraz.gov/town-hall/town-council-meetings/agenda-minutes/

Rows are plain ``/wp-content/uploads/YYYY/MM/Agenda-M-D-YY.pdf`` uploads with the
link text ``Agenda``; sibling links are ``Actions`` and ``Minutes`` and are
dropped. Work Session agendas carry ``Work-Session`` in the filename and are
dropped too, so only the regular meeting agenda survives. The meeting date
lives in the filename (``Agenda-9-3-26``, ``Agenda12-4-25``), with two-digit
years mapped forward from the upload year.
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

_LIST = "https://www.tayloraz.gov/town-hall/town-council-meetings/agenda-minutes/"
_ROW = re.compile(
    r'<a[^>]+href="(https?://[^"]*?/wp-content/uploads/(\d{4})/\d{2}/[^"]+?\.pdf)"[^>]*>\s*Agenda\s*</a>',
    re.I)
_DATE = re.compile(r"(\d{1,2})[-_.](\d{1,2})[-_.](\d{2,4})")


class AzTaylorAdapter(Adapter):
    platform = "taylor"

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=90, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(_LIST).text
        docs: dict[date, Document] = {}
        for href, upload_year in _ROW.findall(page):
            href = html.unescape(href)
            if re.search(r"work[-_ ]?sess", href, re.I):
                continue
            meeting_date = self._date(href, int(upload_year))
            if meeting_date is None or meeting_date < since.date():
                continue
            docs.setdefault(meeting_date, Document(
                source_url=href,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=f"Town Council Agenda {meeting_date:%m-%d-%Y}",
            ))
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    @staticmethod
    def _date(href: str, upload_year: int):
        name = href.rsplit("/", 1)[-1]
        for match in _DATE.finditer(name):
            month, day, year = (int(g) for g in match.groups())
            if year < 100:
                year += upload_year // 100 * 100
                if year < upload_year - 1:
                    year += 100
            try:
                return date(year, month, day)
            except ValueError:
                continue
        return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
