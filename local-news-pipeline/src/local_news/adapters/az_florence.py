# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Florence, AZ — WordPress media library.

Source: https://www.florenceaz.gov/wp-json/wp/v2/media?search=agenda

The town uploads every agenda to its media library, so the REST endpoint is a
complete index: titles read "November 17, 2026 Agenda" and the file name carries
the same date. Council agendas are paged newest-uploaded first, so the walk stops
as soon as meeting dates fall behind the window. Advisory boards (DCFAAC, CSAB,
Planning and Zoning), work sessions and minutes are dropped; the matching packet
rides along as ``alt_url`` so an oversized agenda falls back to it.
"""
from __future__ import annotations

import html
import logging
import re
from datetime import date, datetime
from typing import Iterator

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_API = ("https://www.florenceaz.gov/wp-json/wp/v2/media"
        "?search=agenda&per_page=100&orderby=date&order=desc")
_MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], 1)}
_DATE = re.compile(r"([A-Za-z]{3,9})[ ._-](\d{1,2})[ .,_ -](\d{4})")
_BOARD = re.compile(r"dcfaac|csab|cwrgab|hdac|\bpz\b|planning|design review|"
                    r"board of adjustment", re.I)
_SKIP = re.compile(r"packet|pakcet|minutes|work ?session", re.I)


class AzFlorenceAdapter(Adapter):
    platform = "florence"

    def _get(self, url: str, timeout: int = 120) -> httpx.Response:
        # florenceaz.gov serves an incomplete certificate chain
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=timeout, follow_redirects=True, verify=False)
        resp.raise_for_status()
        return resp

    def _rows(self) -> Iterator[dict]:
        page = 1
        while page <= 8:
            batch = self._get(f"{self.source_url or _API}&page={page}").json()
            if not batch:
                return
            yield from batch
            page += 1

    def list_new_documents(self, since: datetime) -> list[Document]:
        agendas: dict[date, Document] = {}
        ranks: dict[date, int] = {}
        packets: dict[date, str] = {}
        stale = 0
        for row in self._rows():
            title = html.unescape(row["title"]["rendered"]).strip()
            meeting_date = self._date(title) or self._date(row["slug"])
            if meeting_date is None:
                continue
            if meeting_date < since.date():
                stale += 1
                if stale > 40:
                    break
                continue
            url = row["source_url"]
            if _SKIP.search(title):
                if re.search(r"packet|pakcet", title, re.I):
                    packets.setdefault(meeting_date, url)
                continue
            # A board's cancellation notice is not a council meeting; a council
            # cancellation still is.
            if _BOARD.search(title):
                continue
            rank = 1 if re.search(r"amend|updated|correct|revis", title, re.I) else 0
            if ranks.get(meeting_date, -1) >= rank:
                continue
            ranks[meeting_date] = rank
            agendas[meeting_date] = Document(
                source_url=url,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=f"Town Council agenda {meeting_date:%m-%d-%Y}",
                alt_url=packets.get(meeting_date),
            )
        for meeting_date, packet in packets.items():
            doc = agendas.get(meeting_date)
            if doc is not None and doc.alt_url is None:
                doc.alt_url = packet
        return sorted(agendas.values(), key=lambda d: d.meeting_date, reverse=True)

    @staticmethod
    def _date(text: str):
        match = _DATE.search(text)
        if not match:
            return None
        month = _MONTHS.get(match.group(1).lower()[:9])
        if not month:
            return None
        try:
            return date(int(match.group(3)), month, int(match.group(2)))
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
