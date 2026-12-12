# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Pinetop-Lakeside (CivicEngage AgendaCenter) adapter.

Source: https://www.pinetoplakesideaz.gov/AgendaCenter

Unlike Benson's single-board centre, this one lists every board on one page in
`<div class="listing" id="catN">` sections with the board name in the `h2`. Only
the "Town Council" section is read. Rows link
`/AgendaCenter/ViewFile/Agenda/_MMDDYYYY-NNN` and carry the whole label, e.g.
"November 19, 2026 Town Council Regular Meeting Agenda (PDF)" or
"AMENDED - November 5, 2026 Town Regular Meeting Agenda (PDF)".

A meeting can appear twice: a work session and a regular meeting on the same day
(4:00pm and 6:00pm), and an amended agenda beside the original. Dedup keys on
(date, kind) and the amended row wins, since it replaces the earlier text.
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

SECTION_RE = re.compile(r'<div class="listing[^"]*" id="cat(\d+)"(.*?)(?=<div class="listing[^"]*" id="cat|$)', re.S)
HEAD_RE = re.compile(r"<h2[^>]*>(.*?)</h2>", re.S)
ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
LINK_RE = re.compile(r'href="(/AgendaCenter/ViewFile/Agenda/[^"]+)"', re.I)


class AzPinetopLakesideAdapter(Adapter):
    platform = "pinetop-lakeside"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._list_url = (self.source_url or "https://www.pinetoplakesideaz.gov/AgendaCenter").rstrip("/")

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=60, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self._list_url).text
        return self._parse(page, since)

    def _council_section(self, page: str) -> str | None:
        for _cid, body in SECTION_RE.findall(page):
            head = HEAD_RE.search(body)
            if head and "town council" in re.sub(r"<[^>]+>", "", head.group(1)).lower():
                return body
        return None

    def _parse(self, page: str, since: datetime) -> list[Document]:
        section = self._council_section(page)
        if section is None:
            log.warning("pinetop-lakeside: no Town Council section in AgendaCenter")
            return []

        chosen: dict[tuple[date, str], tuple[str, str, date, bool]] = {}
        for row in ROW_RE.findall(section):
            link = LINK_RE.search(row)
            if not link:
                continue
            href = html.unescape(link.group(1))
            label = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", row))).strip()
            md = self._date_from_href(href)
            if md is None or md < since.date():
                continue
            low = label.lower()
            # "Notice of Possible Quorum" rows list which members might attend
            # outside events; a public notice, not a meeting with items.
            if "quorum" in low or "notice of possible" in low:
                continue
            if "work session" in low:
                kind = "Work Session"
            elif "regular" in low:
                kind = "Regular Meeting"
            elif "special" in low:
                kind = "Special Meeting"
            else:
                kind = "Meeting"
            amended = "amended" in low
            key = (md, kind)
            prior = chosen.get(key)
            if prior is None or (amended and not prior[3]):
                chosen[key] = (href, label, md, amended)

        docs: list[Document] = []
        for (md, kind), (href, _label, _d, _amended) in sorted(chosen.items(), reverse=True):
            body_name = f"Town Council {kind}"
            docs.append(
                Document(
                    source_url=urllib.parse.urljoin(self._list_url, href),
                    doc_type="agenda",
                    body_name=body_name,
                    meeting_date=md,
                    title=f"{body_name} {md.isoformat()}",
                )
            )
        return docs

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
