# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""DestinyHosted AgendaQuick adapter (Carefree).

source_url is the board base, https://public.destinyhosted.com/22733/agenda/
(board 22733 = Town of Carefree). Documents are meeting agenda packets: list
pages head each meeting as "November 10, 2026: Town Council Regular Meeting" and
link `agenda.cfm?seq=<id>`; fetch() follows the packet PDF on the same page.

The board list only shows the current month, and `get_month`/`get_year` are
ignored here, so months are walked with `?month=<m>&year=<y>` (1-12).

Carefree posts an Executive Session as its own meeting on the same date as the
regular one. It meets in private ahead of the open meeting and its packet is the
attorney memo, so it is skipped; the regular and special meetings are kept.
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

COUNCIL = ("town council regular", "town council special", "town council work session")
HEAD_RE = re.compile(r"<h[1-6][^>]*>\s*(?P<title>[A-Z][a-z]+ \d{1,2}, \d{4}:\s*[^<]+)</h[1-6]>", re.I)


class AzCarefreeAdapter(Adapter):
    platform = "carefree"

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
                log.warning("carefree month %s failed: %s", query, exc)
                continue
            for seq, label, meeting_date in self._parse_list(page):
                if seq in seen or meeting_date < since.date():
                    continue
                low = label.lower()
                if "executive session" in low:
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
        return self._get(url, timeout=180).content
