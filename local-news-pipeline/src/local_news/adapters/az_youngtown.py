# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Youngtown, AZ - Revize document centre.

The clerk page (`/departments/town_clerk/agendas_minutes.php`) only links the most
recent agenda and minutes. The real archive is Revize's document centre:

    https://www.youngtownaz.org/departments/town_clerk/search_the_archives.php

One 3.1 MB page listing every document the town has ever published (about 1,600
PDFs) as plain anchors, with checksums in the query string:

    .../Documents/Departments/Town Clerk/Agendas and Minutes/2026/11 05 2026 Agenda Final.pdf?t=2026110216

so filtering to `/Agendas and Minutes/` and to names containing `agenda` is enough.
Filenames carry the date as `MM DD YYYY` with spaces (`11 05 2026 Agenda Final.pdf`)
and occasionally as `Agenda Final 10 01 2026.pdf`, so the date is found anywhere in
the name rather than at the front.

Minutes, notices and cancelled rows are skipped. When a date has both an original
and a `Revised Agenda`, the revised one wins. Unlike Camp Verde, Youngtown serves
the PDF happily from the `www` host, so no host swap is needed.
"""
from __future__ import annotations

import html
import logging
import re
from datetime import date, datetime
from urllib.parse import quote

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

ANCHOR_RE = re.compile(
    r'(?s)<a[^>]+href="(?P<href>[^"]*Agendas and Minutes/[^"]+\.pdf[^"]*)"[^>]*>(?P<text>.*?)</a>'
)
DATE_RE = re.compile(r"(?P<m>\d{1,2})\s+(?P<d>\d{1,2})\s+(?P<y>20\d\d)")
SKIP = ("minute", "cancel", "notice", "packet")


class AzYoungtownAdapter(Adapter):
    platform = "youngtown"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def list_new_documents(self, since: datetime) -> list[Document]:
        resp = httpx.get(
            self.source_url, headers=self._headers(), timeout=120, follow_redirects=True
        )
        resp.raise_for_status()
        best: dict[date, tuple[int, str, str]] = {}
        for anchor in ANCHOR_RE.finditer(resp.text):
            name = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", anchor.group("text"))).strip()
            low = name.lower()
            if "agenda" not in low or any(s in low for s in SKIP):
                continue
            date_m = DATE_RE.search(name)
            if not date_m:
                log.info("youngtown: no date in %r", name)
                continue
            try:
                meeting_date = date(
                    int(date_m.group("y")), int(date_m.group("m")), int(date_m.group("d"))
                )
            except ValueError:
                continue
            if meeting_date < since.date() or meeting_date > datetime.now().date():
                continue
            rank = 2 if "revised" in low else 1
            current = best.get(meeting_date)
            if current and current[0] >= rank:
                continue
            href = html.unescape(anchor.group("href"))
            url = href if href.startswith("http") else self._origin + href
            best[meeting_date] = (rank, quote(url, safe=":/?&=%"), name)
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

    @property
    def _origin(self) -> str:
        return "/".join(self.source_url.split("/")[:3])

    def fetch(self, document: Document) -> bytes:
        resp = httpx.get(
            document.source_url,
            headers=self._headers(),
            timeout=240,
            follow_redirects=True,
        )
        resp.raise_for_status()
        return resp.content
