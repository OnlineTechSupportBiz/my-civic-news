# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Colorado City, AZ - per-meeting pages pointing at Google Drive.

`https://www.tocc.us/meetings` links one page per meeting by name
(`/november-town-council-meeting`, `/august-town-council-meeting`), and each page holds
the meeting date in its header plus Google Drive links for the documents:

    Nov 16 17:00 pm   NOVEMBER TOWN COUNCIL MEETING
    [Council Packet]  https://drive.google.com/file/d/<id>/view
    [Agenda]          https://drive.google.com/file/d/<id>/view

There is no listing table and no PDF on the site itself, so the adapter walks the
meeting pages, keeps town council meetings only (planning, landfill and PSPRS pages are
separate), reads the date from the page header as `MMM D`, and stores the Drive *view*
URL. `fetch()` rewrites it to the direct download endpoint
(`drive.google.com/uc?export=download&id=...`), which serves the bytes with no
confirmation interstitial, even for the 34 MB packet.

The year is not printed, so it comes from the document's own upload timestamp: the Drive
file's `Last-Modified` sits next to the meeting it covers, and the meeting is the nearest
such month and day to that stamp. That matters because the site keeps one page per month
and a December page can still hold last year's packet until the new one is posted. Without a
usable timestamp the year falls back to the current one, with a date more than 60 days ahead
read as the previous year. Label text decides the kind: a `packet` label wins over `agenda`,
and pages with only one Document keep it. Packets are large, so runs are slow.
"""
from __future__ import annotations

import email.utils
import logging
import re
from datetime import date, datetime, timedelta

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

PAGE_RE = re.compile(r'href="(/[a-z0-9\-]*town-council-meeting[a-z0-9\-]*)"')
LINK_RE = re.compile(
    r'(?s)<a[^>]+href="https://drive\.google\.com/file/d/(?P<fid>[\w-]+)/view[^"]*"[^>]*>(?P<text>.*?)</a>'
)
DATE_RE = re.compile(r"(?P<mon>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(?P<d>\d{1,2})\b")
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
VIEW = "https://drive.google.com/file/d/{}/view"
DOWNLOAD = "https://drive.google.com/uc?export=download&id={}"


class AzColoradoCityAdapter(Adapter):
    platform = "colorado-city"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _drive_modified(self, fid: str) -> date | None:
        """Upload date of a Drive file, which sits next to the meeting it covers."""
        try:
            resp = httpx.head(
                DOWNLOAD.format(fid), headers=self._headers(), timeout=60, follow_redirects=True
            )
            stamp = resp.headers.get("last-modified")
            if stamp:
                return email.utils.parsedate_to_datetime(stamp).date()
        except Exception as exc:  # no header, no matter: fall back to the year guess
            log.info("colorado-city: no upload date for %s: %s", fid, exc)
        return None

    def _resolve_year(self, month: int, day: int, uploaded: date | None = None) -> date:
        """The year the meeting falls in.

        The page prints the date without a year. The packet's own upload timestamp is the
        reliable signal: a file posted 11 Dec 2025 covers the 15 Dec 2025 meeting, not the
        one a year later. Without a timestamp the current year is assumed, with a date more
        than 60 days ahead read as the previous year.
        """
        today = datetime.now().date()
        if uploaded is not None:
            candidates = []
            for year in (uploaded.year - 1, uploaded.year, uploaded.year + 1):
                try:
                    candidates.append(date(year, month, day))
                except ValueError:  # 29 February
                    continue
            if candidates:
                return min(candidates, key=lambda c: abs((c - uploaded).days))
        candidate = date(today.year, month, day)
        if candidate > today + timedelta(days=60):
            candidate = date(today.year - 1, month, day)
        return candidate

    def list_new_documents(self, since: datetime) -> list[Document]:
        root = "/".join(self.source_url.split("/")[:3])
        index = httpx.get(
            self.source_url, headers=self._headers(), timeout=120, follow_redirects=True
        )
        index.raise_for_status()
        doc_by_date: dict[date, tuple[int, str, str]] = {}
        for path in sorted(set(PAGE_RE.findall(index.text))):
            page = httpx.get(
                root + path, headers=self._headers(), timeout=120, follow_redirects=True
            )
            if page.status_code != 200:
                log.info("colorado-city: %s returned %s", path, page.status_code)
                continue
            plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page.text))
            date_m = DATE_RE.search(plain)
            if not date_m:
                log.info("colorado-city: no date on %s", path)
                continue
            best: tuple[int, str, str] | None = None
            for link in LINK_RE.finditer(page.text):
                label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", link.group("text"))).strip()
                rank = 2 if "packet" in label.lower() else 1
                if best is None or rank > best[0]:
                    best = (rank, link.group("fid"), label)
            if best is None:
                continue
            rank, fid, label = best
            try:
                meeting_date = self._resolve_year(
                    MONTHS[date_m.group("mon").lower()],
                    int(date_m.group("d")),
                    self._drive_modified(fid),
                )
            except ValueError:
                continue
            if meeting_date < since.date() or meeting_date > datetime.now().date() + timedelta(days=60):
                continue
            current = doc_by_date.get(meeting_date)
            if current and current[0] >= rank:
                continue
            title = f"{label} {meeting_date.isoformat()}"
            doc_by_date[meeting_date] = (rank, VIEW.format(fid), title.strip())
        return [
            Document(
                source_url=url,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=title,
            )
            for meeting_date, (_rank, url, title) in sorted(doc_by_date.items())
        ]

    def fetch(self, document: Document) -> bytes:
        match = re.search(r"/file/d/([\w-]+)/", document.source_url)
        if not match:
            raise ValueError(f"unexpected Colorado City source URL: {document.source_url}")
        resp = httpx.get(
            DOWNLOAD.format(match.group(1)),
            headers=self._headers(),
            timeout=420,
            follow_redirects=True,
        )
        resp.raise_for_status()
        return resp.content
