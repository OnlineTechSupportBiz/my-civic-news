# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Pima, AZ - Revize page with root-relative PDF links.

`/town_council/agendas_and_minutes.php` is a Revize page (309 KB of chrome) with one
anchor per document, labelled in plain English:

    November 10, 2026 Agenda Packet   ->  November 10, 2026 Agenda Packet.pdf?t=202611091618420
    October 7, 2026 Special Meeting Agenda Packet
    September 8, 2026 Agenda Packet   ->  September 8, 2026.pdf?t=202609072045400

The hrefs are **relative to the site root**, not to the page directory: resolving them
against `/town_council/` gives a 404, `https://pimatown.az.gov/<name>.pdf` serves the
file. Percent-encode the spaces and keep the `?t=` cache-busting query.

The date lives in the anchor label (`Month D, YYYY`), and the filename does not always
match it (`September 8, 2026 Agenda Packet` points at `September 8, 2026.pdf`), so the
label is the date source. Packets outrank a bare agenda, and minutes, notices and
cancellations are skipped. Packets are image-only scans (22 pages, about 6.6 MB), so
these articles depend on OCR.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime
from urllib.parse import quote

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

ANCHOR_RE = re.compile(r'(?s)<a[^>]+href="(?P<href>[^"]+\.pdf[^"]*)"[^>]*>(?P<text>.*?)</a>')
DATE_RE = re.compile(
    r"(?P<mon>January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(?P<d>\d{1,2}),?\s+(?P<y>20\d\d)",
    re.I,
)
MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
SKIP = ("minute", "cancel", "notice")


class AzPimaAdapter(Adapter):
    platform = "pima"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    @property
    def _origin(self) -> str:
        return "/".join(self.source_url.split("/")[:3])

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
                log.info("pima: no date in %r", label)
                continue
            try:
                meeting_date = date(
                    int(date_m.group("y")),
                    MONTHS[date_m.group("mon").lower()],
                    int(date_m.group("d")),
                )
            except ValueError:
                continue
            if meeting_date < since.date() or meeting_date > datetime.now().date():
                continue
            rank = 2 if "packet" in low else 1
            current = best.get(meeting_date)
            if current and current[0] >= rank:
                continue
            href = anchor.group("href")
            url = href if href.startswith("http") else f"{self._origin}/{href.lstrip('/')}"
            best[meeting_date] = (rank, quote(url, safe=":/?&=%"), label)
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
