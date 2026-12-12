# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Bullhead City (Granicus) adapter.

Bullhead City posts City Council meetings to a Granicus publisher list:
  https://bullheadcity.granicus.com/ViewPublisher.php?view_id=3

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


class AzQueenCreekAdapter(Adapter):
    platform = "queen-creek"

    COUNCIL_TYPES = {
        "Town Council Regular Session",
        "Town Council Regular & Executive Session",
        "Town Council Executive Session",
        "Town Council Special Session",
        "Town Council Study Session",
        "Town Council Work Session",
    }

    MONTHS = {
        "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
        "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12,
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "Jun": 6, "Jul": 7, "Aug": 8,
        "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
    }

    @staticmethod
    def _numeric_date(m) -> date | None:
        try:
            return date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
        except ValueError:
            return None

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
        if "cancellation" in low or "canceled" in low or "executive session" in low:
            return False
        return "town council" in low

    def _parse_list(self, page: str) -> list[tuple[str, date, str, str]]:
        t = html.unescape(page).replace("\xa0", " ")
        out: list[tuple[str, date, str, str]] = []
        # Queen Creek uses numeric dates "11 / 18 / 2026"; Bullhead used
        # "November 17, 2026". Handle both.
        for m in re.finditer(
            r'<td class="listItem"(?: headers="Name")?[^>]*>([^<]+)</td>\s*<td class="listItem"(?: headers="Date")?[^>]*>\s*((?:[A-Z][a-z]+)[\s]+\d{1,2},\s*\d{4}|\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{4})',
            t,
        ):
            name = m.group(1).strip()
            date_str = m.group(2).strip()
            md = self._parse_date(date_str)
            if md is None:
                continue
            tail = t[m.end(): m.end() + 6000]
            agenda_m = re.search(r'href="([^"]*AgendaViewer\.php\?[^"]*)"', tail)
            packet_m = re.search(r'href="([^"]*cloudfront\.net[^"]*\.pdf[^"]*)"', tail, re.I)
            packet_m = packet_m or re.search(r'href="([^"]+\.pdf[^"]*)"[^>]*>\s*Agenda Pack', tail, re.I)
            if not packet_m:
                packet_m = agenda_m
            out.append((
                name,
                md,
                html.unescape(agenda_m.group(1)) if agenda_m else "",
                html.unescape(packet_m.group(1)) if packet_m else "",
            ))
        return out

    @staticmethod
    def _parse_date(s: str) -> date | None:
        s = s.replace("\xa0", " ").strip()
        m = re.match(r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})", s)
        if m:
            month = AzQueenCreekAdapter.MONTHS.get(m.group(1))
            if month:
                return date(int(m.group(3)), month, int(m.group(2)))
            return None
        m = re.match(r"(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{4})", s)
        if m:
            try:
                return date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
            except ValueError:
                return None
        return None

    def fetch(self, document: Document) -> bytes:
        """Return the packet PDF bytes.

        Bullhead City's AgendaViewer.php hands the packet out as
        DocumentViewer.php?file=<name>.pdf (the real PDF). Follow the
        AgendaViewer URL to that DocumentViewer target and download it.
        """
        # two-step like Buckeye: AgendaViewer.php 302 -> Google Docs gview -> S3 PDF
        resp = httpx.get(document.source_url, headers=self._headers(), timeout=60, follow_redirects=False)
        loc = resp.headers.get("Location", "")
        # Queen Creek redirects straight to the S3 packet (Buckeye uses a gview wrapper)
        if loc and ".pdf" in loc and "s3" in loc:
            pdf = httpx.get(loc, headers=self._headers(), timeout=60, verify=False)
            pdf.raise_for_status()
            return pdf.content
        if resp.status_code in (301, 302, 303, 307, 308):
            resp.raise_for_status()
        if loc and "url=" in loc:
            import urllib.parse as _up
            qs = _up.parse_qs(_up.urlparse(loc).query)
            if qs.get("url"):
                target = qs["url"][0]
                pdf = httpx.get(target, headers=self._headers(), timeout=60, verify=False)
                pdf.raise_for_status()
                return pdf.content
        resp = self._get(document.source_url)
        url = str(resp.url)
        if "DocumentViewer.php" in url:
            return resp.content
        m = re.search(r"file=([^&\"]+\.pdf)", url, re.I)
        if m:
            pdf_url = f"{self._host}/DocumentViewer.php?file={urllib.parse.quote(html.unescape(m.group(1)))}&view=1"
            return httpx.get(pdf_url, headers=self._headers(), timeout=60, verify=False).content
        # Fallback: scan the page for a document-viewer link.
        m = re.search(r'DocumentViewer\.php\?file=([^&\"]+\.pdf)', html.unescape(resp.text), re.I)
        if m:
            pdf_url = f"{self._host}/DocumentViewer.php?file={urllib.parse.quote(html.unescape(m.group(1)))}&view=1"
            return httpx.get(pdf_url, headers=self._headers(), timeout=60, verify=False).content
        log.warning("bullheadcity: no packet pdf found at %s", document.source_url)
        return resp.content

    def meeting_date_from_title(self, title: str) -> date | None:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", title)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return None
