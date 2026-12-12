# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Kingman, AZ — CivicPlus published-document folders.

Source: https://www.cityofkingman.gov/government/agendas-minutes/action-agendas/-folder-18

The council folder lists one row per document as
``/home/showpublisheddocument/<id>/<ticks>`` with an aria-label of the form
``Click to download City Council Action Agenda 2026-10-27 PDF file``. Council
rows only, paginating through ``/-npage-N`` until a page falls behind ``since``.
The live NovusAgenda portal behind the same site serves no rows for the posted
date window, so these published action agendas are the reliable record.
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

_HOST = "https://www.cityofkingman.gov"
_FOLDER = f"{_HOST}/government/agendas-minutes/action-agendas/-folder-18"
_ROW = re.compile(
    r'aria-label="Click to download (City Council[^"]*?) (\d{4}-\d{2}-\d{2}) PDF file"'
    r'[^>]*href="(/home/showpublisheddocument/\d+/\d+)"')
_SKIP = ("work session", "cancel")


class AzKingmanAdapter(Adapter):
    platform = "kingman"

    def _get(self, url: str, timeout: int = 120) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent,
                                       "Referer": _FOLDER},
                         timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        docs: dict[date, Document] = {}
        for page_no in range(1, 6):
            url = _FOLDER if page_no == 1 else f"{_FOLDER}/-npage-{page_no}"
            try:
                page = self._get(url).text
            except Exception as exc:
                log.warning("%s: page %d failed: %s", self.platform, page_no, exc)
                break
            rows = _ROW.findall(page)
            if not rows:
                break
            oldest = None
            for label, iso, href in rows:
                if any(tok in label.lower() for tok in _SKIP):
                    continue
                try:
                    meeting_date = date.fromisoformat(iso)
                except ValueError:
                    continue
                oldest = meeting_date if oldest is None else min(oldest, meeting_date)
                if meeting_date < since.date() or meeting_date in docs:
                    continue
                docs[meeting_date] = Document(
                    source_url=_HOST + href,
                    doc_type="agenda",
                    body_name="City Council",
                    meeting_date=meeting_date,
                    title=label,
                )
            if oldest is not None and oldest < since.date():
                break
        listed = sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)
        return listed

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
