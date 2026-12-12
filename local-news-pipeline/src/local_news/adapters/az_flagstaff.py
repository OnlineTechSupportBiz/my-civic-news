# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Flagstaff (DestinyHosted AgendaQuick) adapter.

The city clerk public-meetings page links to a DestinyHosted board:
  https://public.destinyhosted.com/35247/agenda/
The board is NOT the same replay board as Goodyear's /46639/agenda/ — it is
a monthly "View Meetings" list: a table of [date, body, agenda link, results
link]. `source_url` is the board URL (with or without query).

fetch(): the detail URL (?seq=...) GETs the meeting page, which contains a
"Download Packet PDF" link to the agenda packet under /flagsdocs/...
Flagstaff uses the newer AgendaQuick replay-board layout
(div/h3 rows, agenda.cfm?seq= detail pages, /flagsdocs/ packets).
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

# Flagstaff council bodies (label prefix match) — skip cancellations/quorums
# and non-council boards. Flagstaff posts many agenda variants per meeting
# (Draft, FINAL, ES, Special), so match the council family broadly.
COUNCIL = (
    "city council",
)

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}


class AzFlagstaffAdapter(Adapter):
    platform = "flagstaff"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        # Normalise the board URL: strip month/pagination params, keep id.
        url = self.source_url
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        qs.pop("mt", None)
        qs.pop("get_month", None)
        qs.pop("get_year", None)
        qs.pop("dsp", None)
        qs.pop("seq", None)
        qs.pop("month", None)
        qs.pop("year", None)
        base = urllib.parse.urlunparse(urllib.parse.urlparse(url)._replace(
            query=urllib.parse.urlencode(qs, doseq=True)))
        self._base = base.rstrip("/") + "/"

        parts = base.split("/")
        self._host = "/".join(parts[:3])  # https://public.destinyhosted.com

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=30, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        """Council rows from the monthly list newer than `since`."""
        # The board lists one month at a time; walk back month by month from
        # the current month until entries fall below `since`.
        from datetime import date as _date
        today = _date.today()
        pages = []
        y, mo = today.year, today.month
        for _ in range(6):
            pages.append(self._get(f"{self._base}default.cfm?mt=ALL&month={mo}&year={y}").text)
            prev_mo, prev_y = (mo - 1, y) if mo > 1 else (12, y - 1)
            if _date(prev_y, prev_mo, 1) < _date(since.date().year, since.date().month, 1):
                break
            mo, y = prev_mo, prev_y
        entries: list[tuple[str, str, date]] = []
        for page_text in pages:
            entries.extend(self._parse_list(page_text))
        docs: list[Document] = []
        seen: set[str] = set()
        for href, label, meeting_date in entries:
            if meeting_date < since.date():
                continue
            detail = href if href.startswith("http") else urllib.parse.urljoin(self._base, href)
            if detail in seen:
                continue
            seen.add(detail)
            docs.append(
                Document(
                    source_url=detail,
                    doc_type="agenda",
                    body_name=label.strip(),
                    meeting_date=meeting_date,
                    title=f"{label.strip()} — {meeting_date.strftime('%B %-d, %Y')}", 
                )
            )
        return docs

    def _parse_list(self, page: str) -> list[tuple[str, str, date]]:
        """Parse the replay-board rows: <h3>Month D, YYYY: Body</h3> + agenda.cfm?seq= links."""
        t = html.unescape(page)
        out: list[tuple[str, str, date]] = []
        for m in re.finditer(
            r'<h3[^>]*>\s*([A-Z][a-z]+)\s+(\d{1,2}),\s*(\d{4})\s*:\s*([^<]+)</h3>\s*'
            r'<small class="fst-italic">Agenda published[^<]*</small>\s*</div>\s*'
            r'<div class="col-3 col-lg-2">\s*<a href="([^"]*agenda\.cfm\?seq=\d+[^"]*)"',
            t,
        ):
            month_name, day, year, label, href = m.groups()
            label = label.strip()
            if "cancellation" in label.lower() or "executive session" in label.lower():
                continue
            if not any(c in label.lower() for c in getattr(self, "COUNCIL", COUNCIL)):
                continue
            month = MONTHS.get(month_name.lower()) or MONTHS.get(month_name.lower()[:3])
            if not month:
                continue
            try:
                md = date(int(year), month, int(day))
            except ValueError:
                continue
            out.append((html.unescape(href), label, md))
        return out

    def _date_from_cell(self, cell: str) -> date | None:
        m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})", cell)
        if not m:
            return None
        month = MONTHS.get(m.group(1).lower())
        if not month:
            return None
        try:
            return date(int(m.group(3)), month, int(m.group(2)))
        except ValueError:
            return None

    @staticmethod
    def _agenda_href(tr: str) -> str | None:
        m = re.search(r'href="([^"]*agenda_publish\.cfm[^"]*seq=\d+[^"]*)"', tr)
        if m:
            return html.unescape(m.group(1))
        m = re.search(r'href="([^"]*agenda\.cfm[^"]*?seq=\d+[^"]*)"', tr)
        if m:
            return html.unescape(m.group(1))
        return None

    @staticmethod
    def _seq_from_href(href: str) -> int | None:
        m = re.search(r"seq=(\d+)", href)
        return int(m.group(1)) if m else None

    def fetch(self, document: Document) -> bytes:
        """Fetch the detail page and return the packet PDF bytes."""
        page = self._get(document.source_url)
        t = html.unescape(page.text)
        m = re.search(r'href="([^"]*flagsdocs[^"]*\.pdf[^"]*)"', t, re.I)
        m = m or re.search(r'href="([^"]+\.pdf[^"]*)"[^>]*>\s*Download Packet', t, re.I)
        m = m or re.search(r'href="([^"]+\.pdf[^"]*)"[^>]*>\s*DOWNLOAD', t, re.I)
        if not m:
            # Some agendas (e.g. executive session) are HTML-only; fall back to
            # the page text so extraction still has source material.
            log.info("flagstaff HTML-only agenda: %s", document.source_url)
            return page.text.encode("utf-8")
        return self._get(urllib.parse.urljoin(document.source_url, html.unescape(m.group(1)))).content

    def meeting_date_from_title(self, title: str) -> date | None:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", title)
        if m:
            try:
                return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                pass
        m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})", title)
        if m:
            month = MONTHS.get(m.group(1).lower())
            if month:
                try:
                    return date(int(m.group(3)), month, int(m.group(2)))
                except ValueError:
                    pass
        m = re.search(r"(\d{1,2})-(\d{1,2})-(\d{2})-", title)
        if m:
            month, day, yy = int(m.group(1)), int(m.group(2)), int(m.group(3))
            year = 2000 + yy if yy < 80 else 1900 + yy
            try:
                return date(year, month, day)
            except ValueError:
                pass
        return None
