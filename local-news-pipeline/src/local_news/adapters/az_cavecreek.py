# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Cave Creek (DestinyHosted AgendaQuick) adapter.

The town's own site is client-rendered and never lists agenda files; its Agendas
page hands off to the DestinyHosted board at
  https://public.destinyhosted.com/22832/agenda/
(meetings from February 18, 2025 onward; anything earlier sits in a CivicWeb
document centre). Month walking and the packet detail page match Flagstaff, but
the row markup is the newer `h3` + plain `Agenda` column, so the list parse is
its own.
"""
from __future__ import annotations

import html
import logging
import re
import urllib.parse
from datetime import date

from local_news.adapters.az_flagstaff import MONTHS, AzFlagstaffAdapter
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)


class AzCaveCreekAdapter(AzFlagstaffAdapter):
    platform = "cave-creek"
    COUNCIL = ("town council",)

    _ROW = re.compile(
        r'<h3[^>]*>\s*([A-Z][a-z]+)\s+(\d{1,2}),\s*(\d{4})\s*:\s*([^<]+)</h3>'
        r'(?:(?!<h3).)*?href="([^"]*agenda\.cfm\?seq=\d+[^"]*)"',
        re.S,
    )

    def _parse_list(self, page: str) -> list[tuple[str, str, date]]:
        out: list[tuple[str, str, date]] = []
        for month_name, day, year, label, href in self._ROW.findall(html.unescape(page)):
            label = label.strip()
            lowered = label.lower()
            if "cancellation" in lowered or "executive session" in lowered:
                continue
            if not any(c in lowered for c in self.COUNCIL):
                continue
            month = MONTHS.get(month_name.lower())
            if not month:
                continue
            try:
                meeting_date = date(int(year), month, int(day))
            except ValueError:
                continue
            out.append((href, label, meeting_date))
        return out

    def fetch(self, document: Document) -> bytes:
        """The detail page carries one packet link under /CaveCdocs/."""
        page = self._get(document.source_url)
        text = html.unescape(page.text)
        match = re.search(r'href="([^"]*CaveCdocs[^"]*\.pdf[^"]*)"', text, re.I)
        match = match or re.search(r'href="([^"]+\.pdf[^"]*)"', text, re.I)
        if not match:
            log.info("cave-creek HTML-only agenda: %s", document.source_url)
            return page.text.encode("utf-8")
        return self._get(
            urllib.parse.urljoin(document.source_url, match.group(1))).content
