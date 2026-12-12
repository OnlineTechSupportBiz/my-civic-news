# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""El Mirage, AZ — DestinyHosted AgendaQuick board (id=35647).

The city's Granicus publisher (``elmirageaz.granicus.com/ViewPublisher.php``)
does not host the packets: every ``AgendaViewer.php`` row 302s to this
DestinyHosted board. So the board is listed directly, which also gives clean
row labels and dates:

  https://public.destinyhosted.com/agenda_publish.cfm?id=35647

El Mirage publishes most meetings as an **HTML agenda page** (``dsp=ag&seq=N``)
rather than a packet PDF, so ``fetch()`` strips the tags when no packet link is
present. Rows for boards outside the council ("Planning and Zoning Cancellation
Notice", "EM Youth Advisory Commission", subcommittees) and cancellations drop
out via the ``city council`` label filter.
"""
from __future__ import annotations

import html
import re
import urllib.parse
from datetime import date, datetime

import httpx

from local_news.adapters.az_orovalley import AzOroValleyAdapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

_TAGS = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
_ANY = re.compile(r"<[^>]+>")


def _strip_tags(page: str) -> str:
    text = _TAGS.sub(" ", page)
    text = _ANY.sub("\n", text)
    text = html.unescape(text).replace("\xa0", " ")
    return re.sub(r"\n{2,}", "\n", text)


class AzElMirageAdapter(AzOroValleyAdapter):
    platform = "el-mirage"

    def _is_council(self, name: str) -> bool:
        low = name.lower()
        if "cancell" in low or "canceled" in low:
            return False
        return "city council" in low

    def list_new_documents(self, since: datetime) -> list[Document]:
        """Council rows, walking the board's own "Previous Period" links.

        The board's ``get_month`` parameter is a period index whose off-by-one
        behaviour differs by month, and every page still prepends the upcoming
        meetings. Following ``#go-prev`` is exact, so walk that instead and
        dedupe by ``seq``.
        """
        url = "https://public.destinyhosted.com/agenda_publish.cfm?id=35647&mt=ALL"
        entries: list[tuple[str, str, date]] = []
        seen: set[str] = set()
        for _ in range(8):
            page = self._get(url).text
            decoded = html.unescape(page)
            for href, label, meeting_date in self._parse_list(page):
                seq = href[href.find("seq="):] if "seq=" in href else href
                if seq in seen:
                    continue
                seen.add(seq)
                entries.append((href, label, meeting_date))
            prev = re.search(r'id="go-prev"\s+href="([^"]+)"', decoded)
            if not prev:
                break
            dates = [d for _h, _l, d in entries]
            if dates and min(dates) < since.date():
                break
            url = urllib.parse.urljoin("https://public.destinyhosted.com/", prev.group(1))
        docs: list[Document] = []
        for href, label, meeting_date in entries:
            if meeting_date < since.date():
                continue
            if not self._is_council(label):
                continue
            detail = urllib.parse.urljoin(
                "https://public.destinyhosted.com/", html.unescape(href))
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
        for block in re.findall(r"<tr\b[^>]*>(.*?)</tr\s*>", decoded, re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", block, re.S)
            if len(tds) < 2:
                continue
            cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", td))).strip()
                     for td in tds]
            md = self._date_from_cell(cells[0])
            if not md:
                continue
            href = self._agenda_href(html.unescape(block))
            if not href:
                continue
            out.append((href, cells[1], md))
        return out

    def fetch(self, document: Document) -> bytes:
        headers = {"User-Agent": settings.user_agent}
        resp = httpx.get(document.source_url, headers=headers, timeout=60,
                         follow_redirects=True)
        resp.raise_for_status()
        page = html.unescape(resp.text)
        m = re.search(r'href="([^"]+)"[^>]*>\s*(?:DOWNLOAD|Download)[^<]*PACKET', page, re.I)
        if m:
            target = m.group(1)
            url = (self._host + target if target.startswith("/")
                   else urllib.parse.urljoin(document.source_url, target))
            pdf = httpx.get(url, headers=headers, timeout=120)
            pdf.raise_for_status()
            return pdf.content
        # Agenda published as an HTML page — the item text is the document.
        return _strip_tags(page).encode()
