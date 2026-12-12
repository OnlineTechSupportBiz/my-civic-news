# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Tucson, AZ — OnBase Agenda Online (older Hyland layout).

Source: https://tucsonaz.hylandcloud.com/221agendaonline/Meetings/Search?dropid=6

Unlike Tempe's OnBase (which embeds a JSON array), Tucson's board is
server-rendered: one table row per meeting with the body, the type, a
``data-sortable-label`` date and a ``Documents/Downloadfile/<name>.pdf`` link.
The board only carries current meetings, so a few short date windows are read
and deduped by meeting id. Only Mayor & Council rows are kept.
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

_BASE = "https://tucsonaz.hylandcloud.com/221agendaonline/"
_WINDOWS = (5, 6, 8, 2, 3)          # this week, this month, next week, last/this week
_BODY = "Mayor & Council"
_ROW = re.compile(
    r'title="View Agenda for ([^"]{4,90}?)\s+'
    r'(REGULAR MEETING|REGULAR SPECIAL MEETING|STUDY SESSION)\s+on\s+'
    r'(\d{2})/(\d{2})/(\d{4})[^"]*"[^>]*id="lnkMeetingAgenda_(\d+)"',
    re.I,
)
_PDF = re.compile(r'href="([^"]*Downloadfile/[^"]+\.pdf[^"]*)"', re.I)


class AzTucsonAdapter(Adapter):
    platform = "tucson"

    @staticmethod
    def _headers() -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str, timeout: int = 150) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        base = (self.source_url or _BASE).rstrip("/") + "/"
        found: dict[str, Document] = {}
        for window in _WINDOWS:
            page = self._get(f"{base}Meetings/Search?dropid={window}").text
            for row in self._rows(page):
                found.setdefault(row.source_url, row)
        return sorted(found.values(), key=lambda d: d.meeting_date, reverse=True)

    def _rows(self, page: str) -> list[Document]:
        text = html.unescape(page)
        docs: list[Document] = []
        for match in _ROW.finditer(text):
            body, kind, month, day, year, meeting_id = match.groups()
            if not body.strip().lower().startswith(_BODY.lower()):
                continue
            try:
                meeting_date = date(int(year), int(month), int(day))
            except ValueError:
                continue
            docs.append(Document(
                source_url=self._pdf_for(text, meeting_id) or
                f"{_BASE}Meetings/ViewMeeting?id={meeting_id}&doctype=1",
                doc_type="agenda",
                body_name=body.strip(),
                meeting_date=meeting_date,
                title=f"{body.strip()} {kind.title()} — {meeting_date:%B %-d, %Y}",
            ))
        return docs

    @staticmethod
    def _pdf_for(text: str, meeting_id: str) -> str | None:
        match = re.search(
            rf'href="([^"]*Downloadfile/[^"]+?_{meeting_id}_[^"]*\.pdf[^"]*)"', text, re.I)
        if not match:
            return None
        return urllib.parse.urljoin(_BASE, html.unescape(match.group(1)))

    def fetch(self, document: Document) -> bytes:
        """Two-step: the Downloadfile URL only returns a wait page.

        POSTing InvokeDownloadMeetingDocument yields the document name, and the
        bytes come from ViewDocument.
        """
        url = document.source_url
        if "Downloadfile" in url:
            parts = urllib.parse.urlparse(url)
            name = parts.path.rsplit("/", 1)[-1]
            meeting_id = (urllib.parse.parse_qs(parts.query).get("meetingId") or [""])[0]
            doc_type = (urllib.parse.parse_qs(parts.query).get("documentType") or ["1"])[0]
            invoke = (f"{_BASE}Documents/InvokeDownloadMeetingDocument/{name}"
                      f"?meetingId={meeting_id}&documentType={doc_type}")
            resp = httpx.post(invoke, headers=self._headers(), timeout=120)
            resp.raise_for_status()
            served = resp.json()["DocumentName"]
            view = (f"{_BASE}Documents/ViewDocument/{served}?meetingId={meeting_id}"
                    f"&documentType={doc_type}&itemId=0&publishId=0&isSection=false")
            return self._get(view).content
        page = self._get(url).text
        match = _PDF.search(html.unescape(page))
        if not match:
            log.info("tucson HTML-only agenda: %s", url)
            return page.encode("utf-8")
        return self._get(
            urllib.parse.urljoin(url, html.unescape(match.group(1)))).content
