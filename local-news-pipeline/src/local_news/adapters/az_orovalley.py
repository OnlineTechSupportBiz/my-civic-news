# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Town of Oro Valley (DestinyHosted) adapter.

Oro Valley board:
  https://public.destinyhosted.com/agenda_publish.cfm?id=67682
The board is NOT the same replay board as Goodyear's /46639/agenda/ — it is
a monthly "View Meetings" list: a table of [date, body, agenda link, results
link]. `source_url` is the board URL (with or without query).

fetch(): the detail URL (?seq=...) GETs the meeting page, which contains a
"DOWNLOAD PDF PACKET" link to the agenda packet under /glenddocs/...
Same shape as Chandler (agenda_publish.cfm?seq=) with the
/glenddocs/ host root and Oro Valley council labels and /orovalleydocs/ packet root.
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

# Glendale council bodies (label prefix match) — skip cancellations/quorums
# and non-council boards. Glendale minutes/agendas name workshops and
# voting/regular meetings specifically.
COUNCIL = (
    "council regular",
    "council special",
    "council study",
    "council work",
    "town council",
    "council",
)

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}


class AzOroValleyAdapter(Adapter):
    platform = "oro-valley"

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
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        qs.pop("mt", None); qs.pop("get_month", None); qs.pop("get_year", None)
        qs.pop("dsp", None); qs.pop("seq", None); qs.pop("month", None); qs.pop("year", None)
        base = urllib.parse.urlunparse(parsed._replace(query=urllib.parse.urlencode(qs, doseq=True)))
        # Keep only the board path and id without reconstructing a wrong route.
        base = urllib.parse.urlunparse(urllib.parse.urlparse(base)._replace(
            query=urllib.parse.urlencode({k: v for k, v in qs.items() if k == "id"}, doseq=True)))
        self._base = base
        self._host = "/".join(base.split("/")[:3])

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=30, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        """Council rows from the board newer than `since`.

        Marana's DestinyHosted board includes recent months on its base page;
        query each requested month explicitly and merge.
        """
        entries: list[tuple[str, str, date]] = []
        today = date.today()
        year, month = today.year, today.month
        for _ in range(6):
            # The month-filtered URL returns an empty shell (no table) —
            # the board only renders rows on the base page, which always
            # shows the current month. Walk months via prev/next links on
            # the base page is not possible server-side, so use the
            # "Previous Period" URL the board itself exposes.
            page = self._get(
                f"https://public.destinyhosted.com/agenda_publish.cfm"
                f"?id=67682&mt=ALL&get_month={month}&get_year={year}"
            )
            entries.extend(self._parse_list(page.text))
            if month == 1:
                month, year = 12, year - 1
            else:
                month -= 1
            if date(year, month, 1) < since.date().replace(day=1):
                break
        docs: list[Document] = []
        for href, label, meeting_date in entries:
            if meeting_date < since.date():
                continue
            detail = urllib.parse.urljoin("https://public.destinyhosted.com/", html.unescape(href))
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
        out: list[tuple[str, str, date]] = []
        decoded = html.unescape(page)
        # Marana uses both plain <tr> and styled <tr style=...> rows.
        tr_re = re.compile(r"<tr\b[^>]*>(.*?)</tr\s*>", re.S)
        for block in tr_re.findall(decoded):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", block, re.S)
            if len(tds) < 2:
                continue
            cells = [html.unescape(re.sub(r"<[^>]+>", " ", td)).strip() for td in tds]
            cells = [re.sub(r"\s+", " ", c) for c in cells]
            label = cells[1]
            # Marana labels: "Council-Regular", "Council-Special",
            # "Council-Study Session" — normalise hyphens to spaces before
            # the vocab match.
            # A translated label may be "Council Regular Meeting" or
            # "Council Regular Meeting - CANCELED"; match a broader "council" prefix.
            norm = re.sub(r"[-\u2013]", " ", label.lower()).strip()
            if "council" not in norm:
                continue
            if "cancell" in norm or "canceled" in norm or "executive session" in norm:
                continue
            if not any(c in norm for c in COUNCIL):
                continue
            md = self._date_from_cell(cells[0])
            if not md:
                continue
            href = self._agenda_href(html.unescape(block))
            if not href:
                continue
            out.append((href, label, md))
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
        """Meeting page -> DOWNLOAD PDF PACKET link -> packet bytes.

        Full URL variant: the detail page needs the month/year params to
        resolve to the right meeting. Drop them — the fallback also tries
        the plain ?seq= page and any .pdf href.
        """
        resp = self._get(document.source_url)
        text = html.unescape(resp.text)
        m = re.search(r'href="([^"]+)"[^>]*>\s*DOWNLOAD PDF PACKET', text, re.I)
        if not m:
            raise ValueError(f"no packet PDF found on {document.source_url}")
        pdf_path = html.unescape(m.group(1))
        url = self._host + pdf_path if pdf_path.startswith("/") else urllib.parse.urljoin(document.source_url, pdf_path)
        pdf = httpx.get(url, headers=self._headers(), timeout=120)
        pdf.raise_for_status()
        return pdf.content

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
