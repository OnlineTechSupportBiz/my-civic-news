# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""DestinyHosted AgendaQuick adapter (Goodyear).

source_url is the board base, e.g. https://public.destinyhosted.com/46639/agenda/
Documents are meeting agenda packets: the board list links
agenda.cfm?seq=<id>; fetch() downloads the packet PDF (host root + goodydocs
path from the agenda page).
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


class AzGoodyearAdapter(Adapter):
    platform = "destiny"

    COUNCIL = ("city council regular", "city council work session", "city council retreat")

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        # board base: https://public.destinyhosted.com/46639/agenda/
        self._base = self.source_url.rstrip("/") + "/"
        parts = self._base.split("/")
        self._host = "/".join(parts[:3])  # https://public.destinyhosted.com

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=30)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        """Council agenda packets newer than `since` from the board list."""
        resp = self._get(self._base)
        entries = self._parse_list(resp.text)
        docs: list[Document] = []
        for seq, label, meeting_date in entries:
            if meeting_date < since.date():
                continue
            label_low = label.lower()
            if not any(c in label_low for c in self.COUNCIL):
                continue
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
        """Extract (seq, label incl. date, meeting_date) from board list HTML."""
        out: list[tuple[int, str, date]] = []
        # Headings carry 'November 16, 2026: City Council Regular Meeting'
        for m in re.finditer(
            r'<h[1-6][^>]*>\s*(?P<title>[A-Z][a-z]+ \d{1,2}, \d{4}:\s*[^<]+)</h[1-6]>', page, re.I
        ):
            title = html.unescape(m.group("title")).strip()
            try:
                md = datetime.strptime(title.split(":")[0], "%B %d, %Y").date()
            except ValueError:
                continue
            tail = page[m.end(): m.end() + 400]
            link = re.search(r'href="(agenda\.cfm\?seq=(\d+))"', tail, re.I)
            if not link:
                continue
            out.append((int(link.group(2)), title, md))
        return out

    def fetch(self, document: Document) -> bytes:
        """Download the agenda-packet PDF for this agenda page."""
        resp = self._get(document.source_url)
        m = re.search(r'href="([^"]+\.pdf[^"]*)"', resp.text, re.I)
        if not m:
            return resp.text.encode("utf-8")
        pdf_path = html.unescape(m.group(1)).replace(" ", "%20")
        url = self._host + pdf_path if pdf_path.startswith("/") else pdf_path
        pdf = httpx.get(url, headers=self._headers(), timeout=120)
        pdf.raise_for_status()
        return pdf.content

    def meeting_date_from_title(self, title: str) -> date | None:
        try:
            return datetime.strptime(title.split(":")[0], "%B %d, %Y").date()
        except ValueError:
            return None
