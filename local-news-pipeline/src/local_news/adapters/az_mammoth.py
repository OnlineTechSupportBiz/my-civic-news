# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Mammoth, AZ — Vite single-page site with the agenda list baked in.

Source: https://mammothaz.gov/council-agendas

The site renders nothing server-side: every path, including extensions, returns
the same 2.8 KB shell. The document list lives inside the hashed JS bundle the
shell references (``/assets/index-<hash>.js``), so the adapter reads the shell,
pulls the bundle name from it and harvests
``/documents/council-agendas/<name>.pdf`` from the bundle text. File names carry
the date in five different styles (``2024-08-15``, ``01-22-2025``, ``07-23-26``,
``July-18-2024``), all handled; a few carry no year at all and are skipped. An
amended copy outranks the original for the same date.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_BASE = "https://mammothaz.gov"
_LIST = f"{_BASE}/council-agendas"
_BUNDLE = re.compile(r'src="(/assets/index-[^"]+\.js)"')
_FILE = re.compile(r'/documents/council-agendas/[^"\'\\)]+?\.pdf')
_MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], 1)}


class AzMammothAdapter(Adapter):
    platform = "mammoth"

    def _get(self, url: str, timeout: int = 120) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        shell = self._get(self.source_url or _LIST).text
        bundle_path = _BUNDLE.search(shell)
        if not bundle_path:
            log.warning("%s: no bundle reference in the shell", _LIST)
            return []
        bundle = self._get(_BASE + bundle_path.group(1)).text

        docs: dict[date, Document] = {}
        ranks: dict[date, int] = {}
        for path in sorted(set(_FILE.findall(bundle))):
            name = path.rsplit("/", 1)[-1]
            meeting_date = self._date(name)
            if meeting_date is None or meeting_date < since.date():
                continue
            rank = 1 if re.search(r"amend|correct|revise", name, re.I) else 0
            if ranks.get(meeting_date, -1) >= rank:
                continue
            ranks[meeting_date] = rank
            docs[meeting_date] = Document(
                source_url=_BASE + path,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=f"Town Council agenda {meeting_date:%m-%d-%Y}",
            )
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    @staticmethod
    def _date(name: str):
        patterns = (
            (re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})"), "ymd"),
            (re.compile(r"(?<!\d)(\d{1,2})-(\d{1,2})-(\d{4})(?!\d)"), "mdy"),
            (re.compile(r"(?<!\d)(\d{1,2})-(\d{1,2})-(\d{2})(?!\d)"), "mdy"),
        )
        for pattern, order in patterns:
            match = pattern.search(name)
            if not match:
                continue
            first, second, third = (int(g) for g in match.groups())
            year, month, day = ((first, second, third) if order == "ymd"
                                else (third if third > 99 else 2000 + third,
                                      first, second))
            try:
                return date(year, month, day)
            except ValueError:
                continue
        named = re.search(r"([A-Za-z]{3,9})[-_ ]+(\d{1,2})[-_ ,]+(\d{4})", name)
        if named:
            month = _MONTHS.get(named.group(1).lower()[:9])
            if month:
                try:
                    return date(int(named.group(3)), month, int(named.group(2)))
                except ValueError:
                    return None
        return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
