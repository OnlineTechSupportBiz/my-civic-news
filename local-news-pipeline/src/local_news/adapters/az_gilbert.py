# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Gilbert (Hyland AgendaOnline / OnBase) adapter.

Same platform family as Tempe (OnBase AgendaOnline at databankcloud), but
hosted on gilbertdocs/databankcloud branding. The search page embeds a
'"Meetings":[{...}]' JSON array — meeting type, time, availability flags,
AgendaPacketUniqueName. fetch() downloads the packet via DownloadFileBytes.

source_url is the AgendaOnline base, e.g.
https://gilbertaz.databankcloud.com/GilbertAgendaOnline/
"""
from __future__ import annotations

import json
import logging
import re
import urllib.parse
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)


class AzGilbertAdapter(Adapter):
    platform = "gilbert"

    COUNCIL_TYPES = {
        "Council Regular/Special Meeting",
        "Council Regular Meeting",
        "Council Special Meeting",
        "Council Study Session",
        "Council Work Session",
        "Council Retreat",
    }

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._base = self.source_url.rstrip("/") + "/"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=30, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        """Council agenda packets newer than `since` from the search page."""
        page = self._get(f"{self._base}Meetings/Search?dropid=4&mtids=109,108,102,107,101")
        meetings = self._parse_meetings(page.text)
        docs: list[Document] = []
        for m in meetings:
            if not m.get("IsAgendaPacketAvailable"):
                continue
            name = m.get("MeetingTypeName") or ""
            if name not in self.COUNCIL_TYPES and "Council" not in name:
                continue
            try:
                md = datetime.fromisoformat(m["Time"]).date()
            except (KeyError, ValueError):
                continue
            if md < since.date():
                continue
            packet_name = m.get("AgendaPacketUniqueName") or ""
            docs.append(
                Document(
                    source_url=self._packet_url(packet_name, m["ID"]),
                    doc_type="agenda",
                    body_name=name,
                    meeting_date=md,
                    title=m.get("Name") or name,
                )
            )
        return docs

    def _parse_meetings(self, page: str) -> list[dict]:
        idx = page.find('"Meetings":[')
        if idx < 0:
            return []
        i = idx + len('"Meetings":')
        depth = 0
        end = None
        for j, ch in enumerate(page[i:], start=i):
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
            if depth == 0 and ch == "]":
                end = j
                break
        if end is None:
            return []
        try:
            return json.loads(page[i: end + 1])
        except json.JSONDecodeError as exc:
            log.warning("gilbert meetings JSON parse failed: %s", exc)
            return []

    def _packet_url(self, packet_name: str, meeting_id: int) -> str:
        rel = f"Documents/DownloadFileBytes/{packet_name}.pdf?documentType=5&meetingId={meeting_id}&isAttachment=True"
        return urllib.parse.urljoin(self._base, rel)

    def fetch(self, document: Document) -> bytes:
        """Download the agenda-packet PDF bytes."""
        resp = self._get(document.source_url)
        return resp.content

    def meeting_date_from_title(self, title: str) -> date | None:
        m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", title)
        if m:
            return date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
        return None
