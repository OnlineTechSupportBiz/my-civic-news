# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Eagar, AZ - OpenMeeting (OMT) customer portal.

`eagaraz.gov` itself is behind a Fastly JS challenge, but the clerk publishes
through OMT, which serves plain server-rendered HTML:

    https://portal.omt-appserver.com/public/town-of-eagar-az/town-council

The page holds one row per meeting: `Tuesday, November 03, 2026`, `6:00 pm AZ`,
a title like `Regular and Public Hearing 11-03-26`, and two links per row,
`/meeting/<id>/agenda` and `/meeting/<id>/packet`. Those meeting pages are HTML
wrappers that embed the real PDF in an iframe:

    <iframe src="/customerdata/assets/15061/2132/2026.11.03_Agenda_Packet_....pdf">

so fetch() follows `/packet` first and falls back to `/agenda` when the packet
is not posted (slower detail: Eagar lists links for both even when one reads
"Not Available", so the iframe is the honest test, not the row text).

Rows tagged Cancel are skipped. One meeting per date wins, packet over agenda.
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

ROW_RE = re.compile(r"(?s)<tr[^>]*>(?P<body>.*?)</tr>")
DATE_RE = re.compile(r"(?P<mon>[A-Z][a-z]+) (?P<day>\d{1,2}), (?P<year>\d{4})")
MEETING_RE = re.compile(r"/public/[^\"']+/meeting/(?P<id>\d+)/(?P<kind>agenda|packet)")
IFRAME_RE = re.compile(r'<iframe[^>]+src="(?P<src>/customerdata/assets/[^"]+\.pdf)"')
SKIP = ("cancel",)


class AzEagarAdapter(Adapter):
    platform = "eagar"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str, timeout: int = 60) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self.source_url).text
        best: dict[date, tuple[int, str, str]] = {}
        for row in ROW_RE.finditer(page):
            body = row.group("body")
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(body)))
            if not DATE_RE.search(text) or any(s in text.lower() for s in SKIP):
                continue
            date_m = DATE_RE.search(text)
            try:
                meeting_date = datetime.strptime(
                    f"{date_m.group('mon')} {date_m.group('day')} {date_m.group('year')}",
                    "%B %d %Y",
                ).date()
            except ValueError:
                continue
            if meeting_date < since.date():
                continue
            links = {
                m.group("kind"): m.group(0) if m.group(0).startswith("http")
                else self._origin + m.group(0)
                for m in MEETING_RE.finditer(html.unescape(body))
            }
            packet, agenda = links.get("packet"), links.get("agenda")
            if packet:
                rank, wrapper = 2, packet
            elif agenda:
                rank, wrapper = 1, agenda
            else:
                continue
            # Store the real PDF, not the HTML wrapper, so source_urls and the
            # source hash point at the document the article came from.
            url = self._pdf_url(wrapper) or wrapper
            title_m = re.search(r"(?:am|pm) AZ\s+(?P<title>.+?)\s+PDF", text)
            title = (title_m.group("title") if title_m else "Town Council Meeting").strip()
            if meeting_date in best and best[meeting_date][0] >= rank:
                continue
            best[meeting_date] = (rank, url, title)
        return [
            Document(
                source_url=url,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=title,
            )
            for meeting_date, (_rank, url, title) in sorted(best.items())
        ]

    @property
    def _origin(self) -> str:
        parts = self.source_url.split("/")
        return "/".join(parts[:3])

    def _pdf_url(self, wrapper_url: str) -> str | None:
        try:
            page = self._get(wrapper_url).text
        except httpx.HTTPError as exc:
            log.warning("eagar: %s failed: %s", wrapper_url, exc)
            return None
        match = IFRAME_RE.search(page)
        return self._origin + html.unescape(match.group("src")) if match else None

    def fetch(self, document: Document) -> bytes:
        if document.source_url.lower().rsplit("?", 1)[0].endswith(".pdf"):
            return self._get(document.source_url, timeout=300).content
        page = self._get(document.source_url).text
        match = IFRAME_RE.search(page)
        if not match:
            # /packet empty -> try the same meeting's agenda page.
            alternates = {"/packet": "/agenda", "/agenda": "/packet"}
            for old, new in alternates.items():
                if document.source_url.endswith(old):
                    alt = document.source_url[: -len(old)] + new
                    page = self._get(alt).text
                    match = IFRAME_RE.search(page)
                    if match:
                        break
        if not match:
            log.info("eagar: no PDF behind %s", document.source_url)
            return page.encode("utf-8")
        url = self._origin + html.unescape(match.group("src"))
        return self._get(url, timeout=300).content
