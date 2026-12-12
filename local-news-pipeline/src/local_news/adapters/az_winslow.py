# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Winslow, AZ - SuiteOne Media meeting portal.

The city's own site links out to `https://winslowaz.suiteonemedia.com/`, a single
page holding every event in one table: title, a `data-sort` .NET tick stamp, the
printed date, and one cell each for agenda, packet and minutes. Documents are
served from query-string endpoints:

    /event/GetAgendaFile/Agenda?aid=844
    /event/GetAgendaPacketFile/Agenda%20Packet?apid=146
    /event/GetMinutesFile/Minutes?mid=1101

so the ids matter and the URLs are stable enough to store as the source. Packets
are the richer document (about 10 MB against 400 KB for the agenda), so a row's
packet wins and the agenda is the fallback.

Winslow files council business under two recurring titles,
`City Council Regular Meeting (2nd Tuesday)` / `(4th Tuesday)` and
`City Council Special Meetings & Work Sessions`. Cancelled occurrences stay in the
table with no documents attached and are dropped. A regular and a special meeting
can share a date, so documents dedupe on (date, kind), not date alone.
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

ROW_RE = re.compile(r"(?s)<tr[^>]*>(?P<body>.*?)</tr>")
TITLE_RE = re.compile(r'aria-label="Navigate to (?P<title>[^"]+)"')
DATE_RE = re.compile(r">\s*(?P<mon>[A-Z][a-z]{2}) (?P<day>\d{1,2}), (?P<year>\d{4})\s*\|")
PACKET_RE = re.compile(r'href="(?P<href>[^"]*GetAgendaPacketFile[^"]*apid=\d+)"')
AGENDA_RE = re.compile(r'href="(?P<href>[^"]*GetAgendaFile[^"]*aid=\d+)"')
SKIP = ("cancel",)


class AzWinslowAdapter(Adapter):
    platform = "winslow"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._base = "/".join(self.source_url.rstrip("/").split("/")[:3])

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str, timeout: int = 60) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self.source_url).text
        best: dict[tuple[date, str], tuple[int, str, str]] = {}
        for row in ROW_RE.finditer(page):
            body = html.unescape(row.group("body"))
            title_m = TITLE_RE.search(body)
            date_m = DATE_RE.search(body)
            if not title_m or not date_m:
                continue
            title = html.unescape(title_m.group("title")).strip()
            low = title.lower()
            if "city council" not in low or any(s in low for s in SKIP):
                continue
            try:
                meeting_date = datetime.strptime(
                    f"{date_m.group('mon')} {date_m.group('day')} {date_m.group('year')}", "%b %d %Y"
                ).date()
            except ValueError:
                continue
            if meeting_date < since.date():
                continue
            kind = "special" if "special" in low or "work session" in low else "regular"
            packet = PACKET_RE.search(body)
            agenda = AGENDA_RE.search(body)
            if packet:
                rank, href = 2, packet.group("href")
            elif agenda:
                rank, href = 1, agenda.group("href")
            else:
                continue
            url = href if href.startswith("http") else self._base + href
            key = (meeting_date, kind)
            if key not in best or rank > best[key][0]:
                best[key] = (rank, url, title)
        return [
            Document(
                source_url=url,
                doc_type="agenda",
                body_name="City Council",
                meeting_date=meeting_date,
                title=title,
            )
            for (meeting_date, _kind), (_rank, url, title) in sorted(best.items())
        ]

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url, timeout=300).content
