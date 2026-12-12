# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Snowflake, AZ — WordPress uploads on the town council meetings page.

Source: https://www.snowflakeaz.gov/town-hall/town-council-meetings/

Every council document is a ``wp-content/uploads/YYYY/MM/Agenda_YYYY_M_D_*.pdf``
link; the same page also carries minutes and work-session variants. Only
``Agenda_`` files are read, work sessions are dropped when a regular agenda
exists for the same date, and a repost or revision outranks the original.
"""
from __future__ import annotations

import logging
import re
import urllib.parse
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_LIST = "https://www.snowflakeaz.gov/town-hall/town-council-meetings/"
_FILE = re.compile(r'/wp-content/uploads/([^"\']*?\.pdf)', re.I)
_DATE = re.compile(r"Agenda[_-](\d{4})[_-](\d{1,2})[_-](\d{1,2})", re.I)


class AzSnowflakeAdapter(Adapter):
    platform = "snowflake"

    def _get(self, url: str, timeout: int = 150) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self.source_url or _LIST).text
        docs: dict[date, Document] = {}
        ranks: dict[date, int] = {}
        seen: set[str] = set()
        for path in _FILE.findall(page):
            name = path.rsplit("/", 1)[-1]
            if name in seen or not name.lower().startswith("agenda"):
                continue
            seen.add(name)
            match = _DATE.search(urllib.parse.unquote(name))
            if not match:
                continue
            try:
                meeting_date = date(int(match.group(1)), int(match.group(2)),
                                    int(match.group(3)))
            except ValueError:
                continue
            if meeting_date < since.date():
                continue
            rank = 2 if re.search(r"repost|revis|correct|amend", name, re.I) else (
                1 if "worksession" not in name.replace("_", "").lower() else 0)
            if ranks.get(meeting_date, -1) >= rank:
                continue
            ranks[meeting_date] = rank
            docs[meeting_date] = Document(
                source_url=f"https://www.snowflakeaz.gov/wp-content/uploads/{path}",
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=f"Town Council agenda {meeting_date:%m-%d-%Y}",
            )
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
