# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Patagonia, AZ - WordPress page with direct media-library links.

`/mayor-council/meetings-agendas-minutes` embeds 55 PDFs, 24 of them 2026 agendas,
all named and dated by the clerk:

    TOWN-OF-PATAGONIA-REGULAR-COUNCIL-MEETING-AGENDA-10-28-2026.pdf
    TOWN-OF-PATAGONIA-SPECIAL-COUNCIL-MEETING-AGENDA-08-05-2026.pdf
    TOWN-OF-PATAGONIA-REGULAR-COUNCIL-MEETING-AMENDED-AGENDA-07-08-2026.pdf
    TOWN-OF-PATAGONIA-REGULAR-COUNCIL-MEETING-AGENDA-9-09-2026.pdf

so the filename carries both the kind and the date, and a single-digit month shows up
as `9-09-2026`. The date regex accepts both widths. `AMENDED` outranks the original for
the same day, and `COURTESY-NOTICE` files are skipped because they are notices rather
than agendas. Agendas are text PDFs (two pages, about 5,600 characters), so no OCR is
needed.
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

PDF_RE = re.compile(r'https://patagonia-az\.gov/wp-content/uploads/[^"\' ]+\.pdf')
DATE_RE = re.compile(r"(?P<m>\d{1,2})-(?P<d>\d{1,2})-(?P<y>20\d\d)")
SKIP = ("minute", "courtesy-notice", "cancel", "packet")


class AzPatagoniaAdapter(Adapter):
    platform = "patagonia"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def list_new_documents(self, since: datetime) -> list[Document]:
        resp = httpx.get(
            self.source_url, headers=self._headers(), timeout=120, follow_redirects=True
        )
        resp.raise_for_status()
        best: dict[date, tuple[int, str, str]] = {}
        for url in sorted(set(PDF_RE.findall(resp.text))):
            name = url.rsplit("/", 1)[-1]
            low = name.lower()
            if "agenda" not in low or any(s in low for s in SKIP):
                continue
            date_m = DATE_RE.search(name)
            if not date_m:
                log.info("patagonia: no date in %r", name)
                continue
            try:
                meeting_date = date(
                    int(date_m.group("y")), int(date_m.group("m")), int(date_m.group("d"))
                )
            except ValueError:
                continue
            if meeting_date < since.date() or meeting_date > datetime.now().date():
                continue
            rank = 3 if "amended" in low else 2
            current = best.get(meeting_date)
            if current and current[0] >= rank:
                continue
            best[meeting_date] = (rank, url, name)
        return [
            Document(
                source_url=url,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=name,
            )
            for meeting_date, (_rank, url, name) in sorted(best.items())
        ]

    def fetch(self, document: Document) -> bytes:
        resp = httpx.get(
            document.source_url,
            headers=self._headers(),
            timeout=300,
            follow_redirects=True,
        )
        resp.raise_for_status()
        return resp.content
