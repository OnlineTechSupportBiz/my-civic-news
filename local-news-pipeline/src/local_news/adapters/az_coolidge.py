# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Coolidge (IQM2) adapter.

Coolidge posts meetings to an IQM2 citizen portal:
  https://coolidgecityaz.iqm2.com/Citizens/Calendar.aspx

Rows are [date link -> Detail_Meeting.aspx?ID= | Board:/Type: in title |
Agenda (Type=14) | Agenda Packet (Type=1) | Minutes ...]. The packet is
a direct PDF via FileOpen.aspx?Type=1&ID=<n>&Inline=True. fetch() downloads
the packet PDF.

Council-only: Board == "City Council" (not Board of Adjustments etc.).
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


class AzCoolidgeAdapter(Adapter):
    platform = "coolidge"

    MONTHS = {
        "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
        "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
        "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._base = self.source_url.rstrip("/")
        self._host = "/".join(self._base.split("/")[:3])

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=30, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        """City Council rows with an Agenda Packet newer than `since`."""
        page = self._get(self._base)
        rows = self._parse_list(page.text)
        docs: list[Document] = []
        for label, md, detail_href, packet_href in rows:
            if md < since.date():
                continue
            if not packet_href:
                continue
            detail = urllib.parse.urljoin(self._base, detail_href)
            docs.append(
                Document(
                    source_url=detail,
                    doc_type="agenda",
                    body_name=label,
                    meeting_date=md,
                    title=f"{label} — {md.isoformat()}",
                )
            )
        return docs

    def _parse_list(self, page: str) -> list[tuple[str, date, str, str]]:
        t = html.unescape(page)
        out: list[tuple[str, date, str, str]] = []
        for row in re.findall(r'<div class="Row MeetingRow[^"]*"\s*>(.*?)</div>\s*</div>\s*</div>', t, re.S):
            m_detail = re.search(r'href="(/Citizens/Detail_Meeting\.aspx\?ID=\d+)"[^>]*title="([^"]+)"', row)
            if not m_detail:
                continue
            detail_href, title = m_detail.group(1), html.unescape(m_detail.group(2))
            board = re.search(r"Board:\s*([^\r\n]+)", title)
            mtype = re.search(r"Type:\s*([^\r\n]+)", title)
            if not board or board.group(1).strip() != "City Council":
                continue
            if mtype and "executive" in mtype.group(1).lower():
                continue
            m_pkt = re.search(r"href=['\"]([^'\"]*FileOpen\.aspx\?Type=1[^'\"]*)['\"][^>]*>\s*Agenda Packet", row)
            if not m_pkt:
                continue
            date_m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})", title)
            if not date_m:
                continue
            month = self.MONTHS.get(date_m.group(1).lower())
            if not month:
                continue
            md = date(int(date_m.group(3)), month, int(date_m.group(2)))
            out.append((f"City Council {mtype.group(1).strip()}" if mtype else "City Council",
                        md, html.unescape(detail_href), html.unescape(m_pkt.group(1))))
        return out

    def fetch(self, document: Document) -> bytes:
        """Return the Agenda Packet PDF bytes (Type=1 FileOpen)."""
        page = self._get(document.source_url)
        t = html.unescape(page.text)
        m = re.search(r"href=['\"]([^'\"]*FileOpen\.aspx\?Type=1[^'\"]*)['\"][^>]*>\s*Agenda Packet", t)
        if not m:
            # detail page may embed the packet another way
            m = re.search(r"href=['\"]([^'\"]*FileOpen\.aspx\?Type=1[^'\"]*)['\"]", t)
        if not m:
            log.warning("coolidge no packet link on %s", document.source_url)
            return page.content
        return self._get(urllib.parse.urljoin(document.source_url, html.unescape(m.group(1)))).content

    def meeting_date_from_title(self, title: str) -> date | None:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", title)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return None
