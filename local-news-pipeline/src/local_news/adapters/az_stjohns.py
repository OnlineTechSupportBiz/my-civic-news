# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""St. Johns, AZ - Apptegy / Thrillshare document table behind Fastly.

`stjohnsaz.gov/page/meetings-agendas` is a plain document table (Date, Meeting
Type, Agenda, Action, Minutes) but two things make it awkward:

* the whole site sits behind a **Fastly JS client challenge**: a plain HTTP fetch
  returns a 3 KB `/_fs-ch-.../script.js` shell with no table at all, so the list
  needs a real browser (scrapling's StealthyFetcher);
* every document link is an Apptegy short link (`https://aptg.co/XXXXXX`) and the
  table carries no year, only `January 14th`.

So the short link is resolved (plain HTTP, it redirects to
`files-backend.assets.thrillshare.com/documents/asset/uploaded_file/5635/Cosj/...`)
and the meeting date comes from the resolved filename, which reads like
`12.10.2025-Agenda.pdf`. That filename date is the only place the year appears.

Rows tagged Cancelled have no agenda; rows offering only Notice or Minutes are
skipped, and Agenda wins over Special Agenda when a date has both.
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
ANCHOR_RE = re.compile(r'(?s)<a[^>]+href="(?P<href>https://aptg\.co/[^"]+)"[^>]*>(?P<text>.*?)</a>')
FILE_DATE_RE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")


class AzStJohnsAdapter(Adapter):
    platform = "st-johns"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _list_html(self) -> str:
        from scrapling.fetchers import StealthyFetcher

        page = StealthyFetcher.fetch(
            self.source_url,
            headless=True,
            network_idle=True,
            timeout=90_000,
            extra_flags=browser_flags(),
        )
        return page.html_content

    def _resolve(self, short_url: str) -> str:
        """Follow an aptg.co short link to the real document URL.

        Streamed so the PDF body is never downloaded just to read its name.
        """
        with httpx.stream(
            "GET",
            short_url,
            headers=self._headers(),
            timeout=120,
            follow_redirects=True,
        ) as resp:
            resp.raise_for_status()
            return str(resp.url)

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._list_html()
        candidates: dict[date, tuple[int, str, str]] = {}
        for row in ROW_RE.finditer(page):
            body = html.unescape(row.group("body"))
            if "cancelled" in body.lower() or "canceled" in body.lower():
                continue
            links: list[tuple[str, str]] = []
            for a in ANCHOR_RE.finditer(body):
                label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", a.group("text"))).strip().lower()
                links.append((label, a.group("href")))
            agenda = next((href for label, href in links if label == "agenda"), None)
            if not agenda:
                agenda = next(
                    (href for label, href in links if label in ("special agenda", "agenda packet")),
                    None,
                )
            if not agenda:
                continue
            rank = 2 if any(label == "agenda" and href == agenda for label, href in links) else 1
            try:
                url = self._resolve(agenda)
            except httpx.HTTPError as exc:
                log.warning("st-johns: could not resolve %s: %s", agenda, exc)
                continue
            match = FILE_DATE_RE.search(url.rsplit("/", 1)[-1])
            if not match:
                log.info("st-johns: no date in %s, skipped", url)
                continue
            month, day, year = (int(g) for g in match.groups())
            try:
                meeting_date = date(year, month, day)
            except ValueError:
                continue
            if meeting_date < since.date():
                continue
            if meeting_date in candidates and candidates[meeting_date][0] >= rank:
                continue
            candidates[meeting_date] = (rank, url, agenda)
        return [
            Document(
                source_url=url,
                doc_type="agenda",
                body_name="City Council",
                meeting_date=meeting_date,
                title=f"City Council - {meeting_date.isoformat()}",
            )
            for meeting_date, (_rank, url, _short) in sorted(candidates.items())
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
