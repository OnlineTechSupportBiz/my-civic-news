# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Buckeye (Granicus) adapter.

Buckeye posts meetings to a Granicus publisher list:
  https://buckeyeaz.granicus.com/ViewPublisher.php?view_id=1

Rows are [Meeting | Date | Agenda | ... | Agenda Packet | Minutes]. The packet
is a direct CloudFront PDF (d3n9y02raazwpg.cloudfront.net/buckeyeaz/*.pdf).
fetch() returns the PDF bytes directly (the source_url IS the PDF... but for
the frontend to show the Granicus page we carry the AgendaViewer/detail URL
as source_url and return the packet PDF in fetch()).

Council-only: Meeting-name matched against COUNCIL_TYPES + "Council"; skip
Executive Session / cancellations / non-council boards.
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


class AzBuckeyeAdapter(Adapter):
    platform = "buckeye"

    COUNCIL_TYPES = {
        "Regular Council Meeting",
        "Council Workshop",
        "Council Retreat",
        "Special Council Meeting",
        "Council Study Session",
        "City Council Regular Meeting",
    }

    MONTHS = {
        "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
        "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12,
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
        """Council rows with an Agenda Packet newer than `since`."""
        page = self._get(self._base)
        rows = self._parse_list(page.text)
        docs: list[Document] = []
        for name, md, agenda_href, packet_href in rows:
            if md < since.date():
                continue
            if not self._is_council(name):
                continue
            if not packet_href:
                continue
            detail = urllib.parse.urljoin(self._base, agenda_href)
            packet = urllib.parse.urljoin(self._base, packet_href)
            docs.append(
                Document(
                    source_url=detail,
                    doc_type="agenda",
                    body_name=name,
                    meeting_date=md,
                    title=f"{name} — {md.isoformat()}",
                )
            )
        return docs

    def _is_council(self, name: str) -> bool:
        low = name.lower()
        if "executive session" in low or "cancellation" in low:
            return False
        if name in self.COUNCIL_TYPES:
            return True
        return "council" in low and ("meeting" in low or "workshop" in low or "retreat" in low or "study" in low)

    def _parse_list(self, page: str) -> list[tuple[str, date, str, str]]:
        t = html.unescape(page)
        out: list[tuple[str, date, str, str]] = []
        for m in re.finditer(
            r"<td[^>]*>\s*(Regular Council Meeting|Council Workshop|Council Retreat|Special Council[^<]{0,60}|City Council[^<]{0,60})\s*</td>\s*"
            r"<td[^>]*>\s*([A-Z][a-z]+)\s*(\d{1,2}),\s*(\d{4})",
            t,
        ):
            name = m.group(1).strip()
            month = self.MONTHS.get(m.group(2))
            if not month:
                continue
            md = date(int(m.group(4)), month, int(m.group(3)))
            tail = t[m.end(): m.end() + 4000]
            agenda_m = re.search(r'href="([^"]*AgendaViewer[^"]*)"', tail)
            packet_m = re.search(r'href="([^"]*cloudfront\.net[^"]*\.pdf[^"]*)"', tail, re.I)
            packet_m = packet_m or re.search(r'href="([^"]+\.pdf[^"]*)"[^>]*>\s*Agenda Pack', tail, re.I)
            agenda_href = agenda_m.group(1) if agenda_m else packet_m.group(1) if packet_m else ""
            packet_href = packet_m.group(1) if packet_m else ""
            out.append((name, md, html.unescape(agenda_href), html.unescape(packet_href)))
        return out

    def fetch(self, document: Document) -> bytes:
        """Return the packet PDF bytes.

        The AgendaViewer detail URL 302-redirects to a Google Docs viewer
        wrapping the packet PDF on S3 (granicus_production_attachments). We
        fetch without following redirects, unwrap the gview `url=` parameter,
        and GET the direct PDF.
        """
        resp = httpx.get(document.source_url, headers=self._headers(), timeout=30, follow_redirects=False, verify=False)
        location = resp.headers.get("Location") or ""
        m = re.search(r"url=([^&]+)", location)
        if m:
            pdf_url = urllib.parse.unquote(m.group(1))
        else:
            pdf_url = location or document.source_url
        # granicus S3 bucket serves a wildcard-host cert; skip verify.
        return httpx.get(pdf_url, headers=self._headers(), timeout=30, verify=False).content

    def meeting_date_from_title(self, title: str) -> date | None:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", title)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return None
