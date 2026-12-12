# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""DestinyHosted AgendaQuick adapter (Tusayan).

source_url is the board base, https://public.destinyhosted.com/88729/agenda/
(board 88729 = Town of Tusayan, found through the lazyloaded iframe on
tusayan-az.gov/agendas-minutes/, which points at
destinyhosted.com/agenda_publish.cfm?id=88729).

The list heads each meeting as "November 10, 2026: Town Council Regular Meeting"
and links `agenda.cfm?seq=<id>`; fetch() follows the packet PDF on that page. The
board shows only the current month and ignores get_month/get_year, so months are
walked with `?month=<m>&year=<y>`.

Tusayan posts `Town Council Quorum Notice` rows (a notice that three or more
council members will be somewhere, with no packet worth drafting) and the
occasional Executive Session; both are skipped, while Regular and Special
meetings are kept.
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

COUNCIL = ("town council regular", "town council special")
SKIP = ("executive session", "quorum notice", "cancel")
HEAD_RE = re.compile(r"<h[1-6][^>]*>\s*(?P<title>[A-Z][a-z]+ \d{1,2}, \d{4}:\s*[^<]+)</h[1-6]>", re.I)


class AzTusayanAdapter(Adapter):
    platform = "tusayan"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._base = self.source_url.rstrip("/") + "/"
        self._host = "/".join(self._base.split("/")[:3])

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str, timeout: int = 40) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def _months(self, since: datetime) -> list[str]:
        today = date.today()
        year, month = since.year, since.month
        out: list[str] = []
        while (year, month) <= (today.year, today.month):
            out.append(f"?month={month}&year={year}")
            month += 1
            if month > 12:
                month, year = 1, year + 1
        return out

    def list_new_documents(self, since: datetime) -> list[Document]:
        seen: set[int] = set()
        docs: list[Document] = []
        for query in self._months(since):
            try:
                page = self._get(self._base + query).text
            except httpx.HTTPError as exc:
                log.warning("tusayan month %s failed: %s", query, exc)
                continue
            for seq, label, meeting_date in self._parse_list(page):
                if seq in seen or meeting_date < since.date():
                    continue
                low = label.lower()
                if any(s in low for s in SKIP):
                    continue
                if not any(c in low for c in COUNCIL):
                    continue
                seen.add(seq)
                docs.append(
                    Document(
                        source_url=f"{self._base}agenda.cfm?seq={seq}",
                        doc_type="agenda",
                        body_name=label.strip(),
                        meeting_date=meeting_date,
                        title=label.strip(),
                    )
                )
        return docs

    def _parse_list(self, page: str) -> list[tuple[int, str, date]]:
        out: list[tuple[int, str, date]] = []
        for m in HEAD_RE.finditer(page):
            title = html.unescape(m.group("title")).strip()
            try:
                meeting_date = datetime.strptime(title.split(":")[0], "%B %d, %Y").date()
            except ValueError:
                continue
            tail = page[m.end(): m.end() + 500]
            link = re.search(r'href="agenda\.cfm\?seq=(\d+)"', tail, re.I)
            if link:
                out.append((int(link.group(1)), title, meeting_date))
        return out

    def fetch(self, document: Document) -> bytes:
        page = self._get(document.source_url, timeout=60)
        match = re.search(r'href="([^"]+\.pdf[^"]*)"', page.text, re.I)
        if not match:
            return page.text.encode("utf-8")
        path = html.unescape(match.group(1)).replace(" ", "%20")
        url = path if path.startswith("http") else self._host + path
        return self._get(url, timeout=240).content
