# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Hayden, AZ - WordPress meeting archive.

`townofhaydenaz.gov/meetings/` is a Divi page with one paragraph per meeting:

    <p><span><strong>October 19, 2026<br /></strong><em>Regular Meeting</em><br />
       <a href="https://townofhaydenaz.gov/wp-content/uploads/2026/10/Agenda-10-19-26.pdf">
       Notice &amp; Agenda</a><br /><a href="#bottom">Minutes</a></span></p>

Date in a `<strong>`, kind in an `<em>` (`Regular Meeting`, `Special Council
Meeting`, `... Canceled`), then Notice &amp; Agenda and Minutes anchors. Cancelled
meetings are skipped, as are Minutes anchors (the agenda carries the news).

Two hazards:

* the origin is **flaky behind Cloudflare**: it alternates between 403
  `DNS points to prohibited IP` (error 1000) with an 8 KB page and a normal 459 KB
  page, so every request retries a few times and rejects the error page;
* the newest one or two rows (the current meeting and the next one) carry
  `href="#top"` instead of a file, because the clerk edits the row text before the
  PDF is uploaded. There is no `id="top"` anchor to resolve, so those rows are
  skipped until a real URL appears.
"""
from __future__ import annotations

import html
import logging
import re
import time
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

PARA_RE = re.compile(r"(?s)<p>(?P<body>.*?)</p>")
DATE_RE = re.compile(r"(?P<mon>[A-Z][a-z]+) (?P<day>\d{1,2}), (?P<year>20\d\d)")
KIND_RE = re.compile(r"(?s)<em>(?P<kind>.*?)</em>")
AGENDA_RE = re.compile(
    r'(?s)<a[^>]+href="(?P<href>https://townofhaydenaz\.gov/wp-content/uploads/[^"]+\.pdf)"[^>]*>\s*(?:Notice|Notices)s?\s*&amp;\s*Agenda'
)


class AzHaydenAdapter(Adapter):
    platform = "hayden"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str, timeout: int = 60, attempts: int = 5) -> httpx.Response:
        last: httpx.Response | None = None
        for attempt in range(attempts):
            resp = httpx.get(url, headers=self._headers(), timeout=timeout, follow_redirects=True)
            text = resp.text[:800]
            if resp.status_code == 200 and "Cloudflare" not in text:
                return resp
            last = resp
            if attempt < attempts - 1:
                time.sleep(2 + attempt * 2)
        if last is not None:
            last.raise_for_status()
        raise httpx.HTTPError(f"hayden: no response for {url}")

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self.source_url).text
        best: dict[date, str] = {}
        for para in PARA_RE.finditer(page):
            body = para.group("body")
            agenda = AGENDA_RE.search(body)
            if not agenda:
                continue
            date_m = DATE_RE.search(re.sub(r"<[^>]+>", " ", body))
            if not date_m:
                continue
            kind_m = KIND_RE.search(body)
            kind = html.unescape(re.sub(r"<[^>]+>", "", kind_m.group("kind"))) if kind_m else ""
            low = kind.lower()
            if "cancel" in low:
                continue
            try:
                meeting_date = datetime.strptime(
                    f"{date_m.group('mon')} {date_m.group('day')} {date_m.group('year')}",
                    "%B %d %Y",
                ).date()
            except ValueError:
                continue
            if meeting_date < since.date():
                continue
            best[meeting_date] = html.unescape(agenda.group("href"))
        return [
            Document(
                source_url=url,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title="Town Council Meeting",
            )
            for meeting_date, url in sorted(best.items())
        ]

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url, timeout=240).content
