# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Paradise Valley, AZ — Granicus publisher adapter.

List: https://paradisevalleyaz.granicus.com/ViewPublisher.php?view_id=1
Rows are ``Town Council on 2026-11-12 3:00 PM`` in the EventName cell with the
meeting date repeated in the date cell and an ``AgendaViewer.php?view_id=1&
event_id=N`` link. The viewer 302s to a ``docs.google.com/gview?url=<legistar
PDF>`` wrapper, so the real document is the decoded ``url=`` parameter and is
fetched straight from ``paradisevalleyaz.legistar1.com``.

Council only: name must contain ``town council``; cancellations, executive
sessions and the Planning Commission drop out. One document per event id, and
the plain meeting wins over an ``Amended`` copy of the same date.
"""
from __future__ import annotations

import html
import re
import urllib.parse
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

MONTHS = {
    "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
    "July": 7, "August": 8, "September": 9, "October": 10, "November": 11,
    "December": 12,
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "Jun": 6, "Jul": 7, "Aug": 8,
    "Sep": 9, "Sept": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}

_ROW = re.compile(
    r'<td class="listItem" headers="(?:EventName|Name)"[^>]*>([^<]+)</td>\s*'
    r'<td class="listItem"[^>]*>.*?([A-Z][a-z]{2,8} \d{1,2}, \d{4})',
    re.S,
)
_VIEWER = re.compile(
    r'href="([^"]*AgendaViewer\.php\?[^"]*(?:event_id|clip_id)=(\d+)[^"]*)"', re.I)


class AzParadiseValleyAdapter(Adapter):
    platform = "paradise-valley"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._base = self.source_url.rstrip("/")

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, timeout=90, follow_redirects=True,
                         headers={"User-Agent": settings.user_agent})
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self._base).text
        docs: dict[str, Document] = {}
        clean = html.unescape(page).replace("\xa0", " ")
        for chunk in re.split(r'<tr class="(?:odd|even)"', clean)[1:]:
            name_m = _ROW.search(chunk)
            viewer_m = _VIEWER.search(chunk)
            if not name_m or not viewer_m:
                continue
            name = re.sub(r"\s+", " ", name_m.group(1)).strip()
            low = name.lower()
            if "town council" not in low:
                continue
            if "cancel" in low or "executive session" in low:
                continue
            md = self._parse_date(name_m.group(2))
            if md is None or md < since.date():
                continue
            event_id = viewer_m.group(2)
            if event_id in docs:
                continue
            docs[event_id] = Document(
                source_url=urllib.parse.urljoin(self._base, viewer_m.group(1)),
                doc_type="agenda",
                body_name=name,
                meeting_date=md,
                title=name,
            )
        out = list(docs.values())
        out.sort(key=lambda d: d.meeting_date, reverse=True)
        return out

    @staticmethod
    def _parse_date(text: str) -> date | None:
        m = re.match(r"([A-Za-z]+) (\d{1,2}), (\d{4})", text.strip())
        if not m:
            return None
        month = MONTHS.get(m.group(1))
        if not month:
            return None
        try:
            return date(int(m.group(3)), month, int(m.group(2)))
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        """Resolve the gview wrapper to the legistar PDF and return its bytes."""
        with httpx.Client(timeout=120, headers={"User-Agent": settings.user_agent},
                          follow_redirects=False) as client:
            resp = client.get(document.source_url)
            target = ""
            for _hop in range(4):
                if resp.is_redirect:
                    loc = resp.headers.get("location", "")
                    if "gview" in loc:
                        target = urllib.parse.unquote(
                            urllib.parse.parse_qs(
                                urllib.parse.urlparse(loc).query).get("url", [""])[0])
                        break
                    resp = client.get(urllib.parse.urljoin(str(resp.url), loc))
                    continue
                break
        url = target or document.source_url
        pdf = httpx.get(url, timeout=180, follow_redirects=True,
                        headers={"User-Agent": settings.user_agent})
        pdf.raise_for_status()
        return pdf.content
