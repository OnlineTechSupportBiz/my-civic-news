# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Holbrook, AZ — WordPress council-agenda pages backed by Google Drive.

Index (per year): https://holbrookaz.gov/government/council-agenda/{year}-agendas-minutes/

Each row is a Drive link with the meeting in the anchor text, e.g.
``<a href="https://drive.google.com/file/d/<ID>/view">Regular Meeting
01-14-2026</a>``. The adapter walks the requested year and the current one,
takes Regular/Special Meeting rows (Minutes rows are dropped), reads the date
from the label, and translates the link to a direct download
(``uc?export=download&id=<ID>``). Drive serves a virus-scan interstitial
instead of the file on large documents, so ``fetch()`` retries with
``confirm=t`` when the first body is not a PDF.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_BASE = "https://holbrookaz.gov/government/council-agenda"
_LINK = re.compile(
    r'href="https://drive\.google\.com/file/d/([A-Za-z0-9_-]{20,})/[^"]*"[^>]*>([^<]{3,120})<')
_DATE = re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})")
_MONTH = re.compile(r"([A-Z][a-z]+)\s+(\d{1,2}),?\s+(\d{4})")
_MONTHS = {m: i for i, m in enumerate(
    ("January February March April May June July August September October November December").split(), 1)}


class AzHolbrookAdapter(Adapter):
    platform = "holbrook"

    COUNCIL = ("regular meeting", "special meeting", "council")

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=90, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        docs: dict[tuple[object, str], Document] = {}
        seen: set[str] = set()
        years = {since.year, datetime.now().year}
        for year in sorted(years, reverse=True):
            try:
                page = self._get(f"{_BASE}/{year}-agendas-minutes/").text
            except Exception as exc:
                log.warning("%s: year page %s failed: %s", self.platform, year, exc)
                continue
            for file_id, label in _LINK.findall(page):
                if file_id in seen:
                    continue
                low = label.lower()
                if any(tok in low for tok in self.COUNCIL) is False:
                    continue
                if "minute" in low:
                    continue
                meeting_date = self._date_from(label)
                if meeting_date is None or meeting_date < since.date():
                    continue
                seen.add(file_id)
                # Two links can carry the same meeting (original + amended);
                # keep the later row, which is the amended file.
                key = (meeting_date, re.sub(r"\(amended\)", "", low).strip())
                docs[key] = Document(
                    source_url=("https://drive.google.com/uc?export=download&id="
                                f"{file_id}"),
                    doc_type="agenda",
                    body_name="City Council",
                    meeting_date=meeting_date,
                    title=label.strip(),
                )
        out = sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)
        return out

    @staticmethod
    def _date_from(label: str):
        from datetime import date

        m = _DATE.search(label)
        if m:
            month, day, year = (int(g) for g in m.groups())
            try:
                return date(year, month, day)
            except ValueError:
                pass
        m = _MONTH.search(label)
        if m and m.group(1) in _MONTHS:
            try:
                return date(int(m.group(3)), _MONTHS[m.group(1)], int(m.group(2)))
            except ValueError:
                pass
        return None

    def fetch(self, document: Document) -> bytes:
        raw = self._get(document.source_url).content
        if raw[:5] == b"%PDF-" or len(raw) > 200_000:
            return raw
        # Virus-scan interstitial: retry with the confirm token.
        resp = self._get(document.source_url + "&confirm=t").content
        return resp if len(resp) > len(raw) else raw
