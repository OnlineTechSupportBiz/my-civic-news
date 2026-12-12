# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Winkelman, AZ - WordPress page of council agendas and minutes.

`https://winkelmanaz.gov/meeting-minutes/` is one plain WordPress page listing every
file as a link whose text is the meeting date and whose target names the kind:

    6/8/26     wp-content/uploads/2026/06/2026_June-8-Agenda.pdf
    12/09/24   wp-content/uploads/2024/12/12_9_24_MM.pdf      <- minutes

So the date comes from the anchor text (`M/D/YY`, two digit years read as 20xx) and the
kind from the filename: `_MM` and `minutes` are skipped, an `agenda` filename is kept.

The town posts agendas rarely. Through 2026 the only agenda on the page is June 8, so a
backfill has to reach back to January to find anything; that is the town's posting
pattern, not a listing failure.

Plain httpx is enough here: no bot wall, no vendor, no script rendering.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

LINK_RE = re.compile(r'(?s)<a[^>]+href="(?P<href>[^"]+\.pdf)"[^>]*>(?P<text>.*?)</a>', re.I)
DATE_RE = re.compile(r"(?P<m>\d{1,2})\s*/\s*(?P<d>\d{1,2})\s*/\s*(?P<y>\d{2,4})\b")


class AzWinkelmanAdapter(Adapter):
    platform = "winkelman"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def list_new_documents(self, since: datetime) -> list[Document]:
        resp = httpx.get(
            self.source_url, headers=self._headers(), timeout=120, follow_redirects=True
        )
        resp.raise_for_status()
        found: dict[date, Document] = {}
        for match in LINK_RE.finditer(resp.text):
            href = match.group("href")
            label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", match.group("text"))).strip()
            name = href.rsplit("/", 1)[-1].lower()
            if "_mm" in name or "minute" in name:
                continue
            if "agenda" not in name and "agenda" not in label.lower():
                continue
            date_m = DATE_RE.search(label)
            if not date_m:
                log.info("winkelman: no date for %s", name)
                continue
            year = int(date_m.group("y"))
            if year < 100:
                year += 2000
            try:
                meeting_date = date(year, int(date_m.group("m")), int(date_m.group("d")))
            except ValueError:
                continue
            if meeting_date < since.date() or meeting_date > datetime.now().date():
                continue
            if meeting_date in found:
                continue
            found[meeting_date] = Document(
                source_url=href,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=f"Town Council Agenda {meeting_date.isoformat()}",
            )
        return [found[d] for d in sorted(found)]

    def fetch(self, document: Document) -> bytes:
        resp = httpx.get(
            document.source_url, headers=self._headers(), timeout=240, follow_redirects=True
        )
        resp.raise_for_status()
        return resp.content
