# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Quartzsite, AZ — Document Center agenda listing.

Source: https://www.ci.quartzsite.az.us/government/town_council/agendas___minutes.php

One page carries every year, each a ``### <year>`` heading with ``#### Agendas``,
``#### Minutes`` and ``#### Notices`` subsections. Only the Agendas block of a
year is read. File names start with ``MMDDYY`` (``021026``, and one typo
``0210t26``), so the digits are stripped from the name and the resulting six
become the date. The ``?t=...`` query is a cache stamp and is kept as-is.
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

_LIST = "https://www.ci.quartzsite.az.us/government/town_council/agendas___minutes.php"
_YEAR = re.compile(r"<h3[^>]*>\s*(\d{4})", re.I)
_SUBSECTION = re.compile(r"<h4[^>]*>\s*([A-Za-z ]{3,20})", re.I)
_LINK = re.compile(
    r'href="([^"]+\.pdf[^"]*)"[^>]*>(?:<[^>]+>)*([^<]{2,120})</a>', re.I)


class AzQuartzsiteAdapter(Adapter):
    platform = "quartzsite"

    def _get(self, url: str, timeout: int = 150) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self.source_url or _LIST).text
        docs: dict[date, Document] = {}
        ranks: dict[date, int] = {}
        for block in self._year_blocks(page):
            for url, label in _LINK.findall(block):
                meeting_date = self._date(url.rsplit("/", 1)[-1])
                if meeting_date is None or meeting_date < since.date():
                    continue
                rank = 2 if re.search(r"amend|correct|revise", label, re.I) else (
                    1 if "packet" in label.lower() else 0)
                current = docs.get(meeting_date)
                if current is not None and ranks.get(meeting_date, 0) < rank:
                    docs.pop(meeting_date)
                elif current is not None:
                    continue
                docs[meeting_date] = Document(
                    source_url=urllib.parse.unquote(url),
                    doc_type="agenda",
                    body_name="Town Council",
                    meeting_date=meeting_date,
                    title=re.sub(r"\s+", " ", label).strip(),
                )
                ranks[meeting_date] = rank
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    @staticmethod
    def _year_blocks(page: str) -> list[str]:
        """Each year's Agendas subsection, Action Agenda folded in."""
        blocks = []
        heads = list(_YEAR.finditer(page))
        for index, head in enumerate(heads):
            end = heads[index + 1].start() if index + 1 < len(heads) else len(page)
            section = page[head.end():end]
            marks = list(_SUBSECTION.finditer(section))
            for position, mark in enumerate(marks):
                if "agenda" not in mark.group(1).lower():
                    continue
                end = (marks[position + 1].start()
                       if position + 1 < len(marks) else len(section))
                blocks.append(section[mark.end():end])
        return blocks

    @staticmethod
    def _date(name: str):
        digits = re.sub(r"\D", "", urllib.parse.unquote(name))[:6]
        if len(digits) < 6:
            return None
        month, day, year = int(digits[:2]), int(digits[2:4]), int(digits[4:6])
        try:
            return date(2000 + year, month, day)
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
