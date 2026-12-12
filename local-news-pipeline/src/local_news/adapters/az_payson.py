# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Payson (Granicus) adapter.

Payson publishes council meetings to a Granicus publisher list:
  https://payson.granicus.com/ViewPublisher.php?view_id=17

view_id 17 is the live "Council Meeting View NEW" list; the low ids (2, 12, 14,
11) are 2006-2009 archive views that end years ago, so the id is hardcoded and
never discovered by walking. Rows are [Meeting | Date | Agenda | Video |
Minutes]; the Agenda cell is an AgendaViewer.php link that answers 302 straight
to the packet PDF on granicus_production_attachments.s3.amazonaws.com, which is
what fetch() follows.

The list carries 780+ rows back to 2005 and no paging, so the whole page is read
and rows are filtered by their hidden epoch timestamp.

Labels vary by era ("Payson Town Council - Regular", "Special Council Meeting",
"Council Workstudy"), so council is matched on "council" and Executive Session
and cancellations are dropped. Work studies are meetings in the open and kept.
"""
from __future__ import annotations

import html
import logging
import re
import urllib.parse
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

ROW_RE = re.compile(
    r'<td class="listItem"[^>]*headers="Name"[^>]*>\s*(?P<name>[^<]{1,80})</td>\s*'
    r'<td class="listItem"[^>]*headers="Date[^"]*"[^>]*>\s*'
    r'<span style="display:none;">(?P<epoch>\d{9,11})</span>',
    re.S,
)


class AzPaysonAdapter(Adapter):
    platform = "payson"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._base = self.source_url.rstrip("/")
        self._host = "/".join(self._base.split("/")[:3])

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=90, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self._base)
        docs: list[Document] = []
        seen: set[str] = set()
        for name, meeting_date, clip, agenda in self._parse_list(page.text):
            if meeting_date < since.date() or clip in seen:
                continue
            if not self._is_council(name):
                continue
            seen.add(clip)
            docs.append(
                Document(
                    source_url=urllib.parse.urljoin(self._base, agenda),
                    doc_type="agenda",
                    body_name=name,
                    meeting_date=meeting_date,
                    title=f"{name} {meeting_date.isoformat()}",
                )
            )
        return docs

    @staticmethod
    def _is_council(name: str) -> bool:
        low = name.lower()
        if "executive session" in low or "cancel" in low:
            return False
        return "council" in low

    def _parse_list(self, page: str) -> list[tuple[str, date, str, str]]:
        """(label, meeting date, clip id, agenda href) for each row."""
        t = html.unescape(page).replace("\xa0", " ")
        out: list[tuple[str, date, str, str]] = []
        for m in ROW_RE.finditer(t):
            try:
                meeting_date = datetime.fromtimestamp(int(m.group("epoch"))).date()
            except (ValueError, OSError):
                continue
            tail = t[m.end(): m.end() + 1500]
            agenda = re.search(r'href="([^"]*AgendaViewer\.php\?[^"]*)"', tail)
            clip = re.search(r"clip_id=(\d+)", agenda.group(1)) if agenda else None
            if not agenda or not clip:
                continue
            out.append((m.group("name").strip(), meeting_date, clip.group(1), agenda.group(1)))
        return out

    def fetch(self, document: Document) -> bytes:
        """Return the packet PDF, following the AgendaViewer redirect to S3."""
        resp = httpx.get(document.source_url, headers=self._headers(), timeout=90, follow_redirects=False)
        location = resp.headers.get("Location", "")
        if resp.status_code in (301, 302, 303, 307, 308) and location:
            target = urllib.parse.urljoin(document.source_url, location)
            pdf = httpx.get(target, headers=self._headers(), timeout=180, verify=False)
            pdf.raise_for_status()
            if pdf.content[:5] == b"%PDF-":
                return pdf.content
            log.warning("payson: redirect target was not a pdf: %s", target)
            return pdf.content
        resp.raise_for_status()
        if resp.content[:5] == b"%PDF-":
            return resp.content
        log.warning("payson: no pdf at %s", document.source_url)
        return resp.content
