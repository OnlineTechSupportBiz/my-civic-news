# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Huachuca City, AZ - WordPress document-library plugin.

`/town-government/council-agendas-minutes/` is a document library driven by a
base64 `d` parameter plus a list index:

    ?d=LzIwMjY%3D&m1dll_index_get=6     # "/2026", index 6 = agendas
    ?d=LzIwMjY%3D&m1dll_index_get=7     # index 7 = minutes, not used

`LzIwMjY=` is just `base64("/2026")`, so any year is addressable. The agenda index
lists packets as well as agendas, named with a `MM-DD-YYYY` prefix:

    11-12-2026 Regular Meeting Packet.pdf
    11-12-2026 Regular Meeting Agenda.pdf
    09-17-2026 Work Session Meeting Agenda.pdf
    07-16-2026 Public Hearing and Special Session Agenda.pdf

Packets are preferred (13 MB with staff reports) and rank above the bare agenda for
the same date. The hrefs carry a `?_wpnonce` and a doubled slash
(`huachucacityaz.gov//Documents/...`) and are fetched verbatim. Minutes are skipped,
work sessions and public hearings are kept and deduped onto their own dates.

Note the directory itself 403s; only the plugin list and the individual files serve.
"""
from __future__ import annotations

import base64
import html
import logging
import re
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

DOC_RE = re.compile(
    r'(?s)<a[^>]+href="(?P<href>https://huachucacityaz\.gov//Documents/AgendasMinutes/Council/Agendas/[^"]+\.pdf[^"]*)"[^>]*>(?P<text>.*?)</a>'
)
DATE_RE = re.compile(r"(?P<m>\d{2})-(?P<d>\d{2})-(?P<y>\d{4})")


class AzHuachucaCityAdapter(Adapter):
    platform = "huachuca-city"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _page(self, url: str) -> str:
        resp = httpx.get(url, headers=self._headers(), timeout=120, follow_redirects=True)
        resp.raise_for_status()
        return resp.text

    def list_new_documents(self, since: datetime) -> list[Document]:
        best: dict[date, tuple[int, str, str]] = {}
        for year in range(since.year, datetime.now().year + 1):
            token = base64.b64encode(f"/{year}".encode()).decode().replace("=", "%3D")
            page = self._page(f"{self.source_url}?d={token}&m1dll_index_get=6")
            for match in DOC_RE.finditer(page):
                name = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", match.group("text"))).strip()
                low = name.lower()
                if "minute" in low:
                    continue
                date_m = DATE_RE.search(name)
                if not date_m:
                    log.info("huachuca-city: no date in %r", name)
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
                best[meeting_date] = (rank, html.unescape(match.group("href")), name)
        return [
            Document(
                source_url=url,
                doc_type="agenda",
                body_name="City Council",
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
