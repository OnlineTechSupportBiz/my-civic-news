# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Duncan, AZ - WordPress media library listing.

`/home/government/town-meeting-agendas-minutes/` is a plain WordPress page whose
links point straight into the media library:

    https://duncanaz.us/wp-content/uploads/2026/09/09.10.2026-Regular-Meeting-Agenda-Packet.pdf

One link per meeting, about 168 agenda links back to 2018, with the date and the kind
in the anchor text as `MM.DD.YYYY <kind>`:

    11.12.2026 Regular Meeting Agenda Packet
    08.13.2026 Public Hearing and Regular Meeting Agenda Packet
    06.11.2026 Public Hearing and Special Meeting Agenda Packet

The anchor text is the reliable date source, the filename repeats it but is not always
consistent (`11.12.2026-Regular-Meeting-Agenda-Packet1.pdf`). Every meeting ships one
combined packet, so there is nothing to rank, but a `packet` label still outranks a
bare `agenda` if the town ever posts both. Minutes, cancellations and notices are
skipped. Packets are scan-only (56 pages, no text layer, about 1.9 MB), so these
articles depend on OCR.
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

ANCHOR_RE = re.compile(r'(?s)<a[^>]+href="(?P<href>[^"]+\.pdf)"[^>]*>(?P<text>.*?)</a>')
DATE_RE = re.compile(r"(?P<m>\d{1,2})[.\-/](?P<d>\d{1,2})[.\-/](?P<y>20\d\d)")
SKIP = ("minute", "cancel", "notice")


class AzDuncanAdapter(Adapter):
    platform = "duncan"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def list_new_documents(self, since: datetime) -> list[Document]:
        resp = httpx.get(
            self.source_url, headers=self._headers(), timeout=120, follow_redirects=True
        )
        resp.raise_for_status()
        best: dict[date, tuple[int, str, str]] = {}
        for anchor in ANCHOR_RE.finditer(resp.text):
            label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", anchor.group("text"))).strip()
            low = label.lower()
            if "agenda" not in low or any(s in low for s in SKIP):
                continue
            date_m = DATE_RE.search(label)
            if not date_m:
                log.info("duncan: no date in %r", label)
                continue
            try:
                meeting_date = date(
                    int(date_m.group("y")), int(date_m.group("m")), int(date_m.group("d"))
                )
            except ValueError:
                continue
            if meeting_date < since.date() or meeting_date > datetime.now().date():
                continue
            rank = 2 if "packet" in low else 1
            current = best.get(meeting_date)
            if current and current[0] >= rank:
                continue
            best[meeting_date] = (rank, html.unescape(anchor.group("href")), label)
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
