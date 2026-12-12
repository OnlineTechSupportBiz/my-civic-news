# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Parker, AZ - Apptegy Documents module behind a Fastly challenge.

`townofparkeraz.com` serves a 3 KB Fastly `Client Challenge` shell to plain HTTP
clients, so the folder pages are rendered with scrapling's StealthyFetcher.

Folder tree (ids are internal and stable, names are not):

    /documents/departments/town-clerk/council-agenda/25481818     <- "Council Agenda"
      .../council-agenda/2026-agenda/25481833                     <- one folder per year

A year folder lists one PDF per meeting, linked straight at
`files-backend.assets.thrillshare.com/documents/asset/uploaded_file/4181/Top/<uuid>`,
with the date and kind in the file NAME, not in any metadata:

    11-17-26 MEETING AGENDA            (two-digit years appear from 2026 on)
    04-07-2026 MEETING AGENDA
    04-16-2026 WORK SESSION AGENDA
    07-07-2026 AMENDED AGENDA
    09-22-2026 SPECIAL MEETING AGENDA
    05-19-2026 Canceled Meeting Notice

So the date comes from the filename with a 2-digit year assumed to be 20xx.
Cancelled notices are skipped, an AMENDED agenda outranks the original for the
same date, and work sessions and special meetings are kept because Parker files
real business there.

Parker publishes agendas only (roughly 350 KB, no staff-report packet), so the
drafts rest on the agenda text alone.
"""
from __future__ import annotations

import html
import logging
import re
from datetime import date, datetime

import httpx

from local_news.adapters._browser import browser_flags
from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

ROW_RE = re.compile(r"(?s)<tr[^>]*>(?P<body>.*?)</tr>")
PDF_RE = re.compile(r'href="(?P<href>https://files-backend\.assets\.thrillshare\.com/[^"]+)"')
NAME_RE = re.compile(r"Name:\s*(?P<name>.+?)\s+Type:")
DATE_RE = re.compile(r"(?P<m>\d{1,2})-(?P<d>\d{1,2})-(?P<y>\d{2,4})")
YEAR_FOLDER_RE = re.compile(r'(?s)<a[^>]+href="(?P<href>/documents/[^"]*?/(?P<year>20\d\d)-agendas?/[^"]+)"')
SKIP = ("cancel",)


class AzParkerAdapter(Adapter):
    platform = "parker"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _render(self, url: str) -> str:
        from scrapling.fetchers import StealthyFetcher

        page = StealthyFetcher.fetch(
            url,
            headless=True,
            network_idle=True,
            timeout=120_000,
            extra_flags=browser_flags(),
        )
        return page.html_content

    def _year_folders(self, html_text: str) -> dict[int, str]:
        origin = "/".join(self.source_url.split("/")[:3])
        return {
            int(m.group("year")): origin + html.unescape(m.group("href"))
            for m in YEAR_FOLDER_RE.finditer(html_text)
        }

    def list_new_documents(self, since: datetime) -> list[Document]:
        root = self._render(self.source_url)
        folders = self._year_folders(root)
        years = {y for y in folders if y >= since.year}
        if not years:
            log.info("parker: no year folder for %s", since.year)
        best: dict[date, tuple[int, str, str]] = {}
        for year in sorted(years):
            page = self._render(folders[year])
            for row in ROW_RE.finditer(page):
                body = html.unescape(row.group("body"))
                text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))
                name_m = NAME_RE.search(text)
                pdf_m = PDF_RE.search(body)
                if not name_m or not pdf_m:
                    continue
                name = re.sub(r"\s+", " ", name_m.group("name")).strip()
                low = name.lower()
                if any(s in low for s in SKIP) or "agenda" not in low:
                    continue
                date_m = DATE_RE.search(name)
                if not date_m:
                    log.info("parker: no date in %r", name)
                    continue
                year_part = int(date_m.group("y"))
                if year_part < 100:
                    year_part += 2000
                try:
                    meeting_date = date(year_part, int(date_m.group("m")), int(date_m.group("d")))
                except ValueError:
                    continue
                if meeting_date < since.date():
                    continue
                rank = 3 if "amended" in low else 2 if "meeting agenda" in low else 1
                current = best.get(meeting_date)
                if current and current[0] >= rank:
                    continue
                best[meeting_date] = (rank, html.unescape(pdf_m.group("href")), name)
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
            timeout=240,
            follow_redirects=True,
        )
        resp.raise_for_status()
        return resp.content
