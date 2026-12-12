# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Miami, AZ — WordPress uploads on the town clerk's public-meetings page.

Source: https://miamiaz.gov/departments/town-clerk/public-meetings/

Rows are ``/wp-content/uploads/YYYY/MM/MMDDYY-<label>.pdf`` with the link text
naming the kind: ``Agenda`` (regular or special), ``Agenda`` on a public
hearing pair, or noise (``Draft Minutes``, ``Minutes``, ``Addendum``,
``Notice``). The town posts a separate row per kind, and work sessions carry
``WORK-SSN``/``WS-`` in the filename and are dropped. The meeting date is the
filename prefix, resolved against the upload directory year.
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

_LIST = "https://miamiaz.gov/departments/town-clerk/public-meetings/"
_ROW = re.compile(
    r'<a[^>]+href="(https://miamiaz\.gov/wp-content/uploads/\d{4}/\d{2}/[^"]+?\.pdf)"[^>]*>'
    r'([^<]{2,70})</a>', re.I)
_DATE = re.compile(r"^(\d{2})(\d{2})(\d{2})(?:[^0-9]|$)")
_UPLOAD = re.compile(r"/uploads/(\d{4})/(\d{2})/")
# Bare "-Agenda.pdf" rows are boards and scraped web pages, not council.
_KEEP_FILE = ("reg-mtg", "spcl")
_SKIP_FILE = ("work-ssn", "-ws-", "ws-minutes", "budget-ws", "addendum", "notice",
              "not_agen", "minutes")


class AzMiamiAdapter(Adapter):
    platform = "miami"

    def _get(self, url: str, timeout: int = 120) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=timeout, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(_LIST).text
        picked: dict[date, Document] = {}
        for href, label in _ROW.findall(page):
            href = html.unescape(href)
            name = href.rsplit("/", 1)[-1].lower()
            if not any(tok in name for tok in _KEEP_FILE):
                continue
            if any(tok in name for tok in _SKIP_FILE):
                continue
            if "spcl" in name or "special" in label.lower():
                kind = "Special Meeting"
            elif "ph" in name.split("-") or "public hearing" in label.lower():
                kind = "Public Hearing and Regular Meeting"
            else:
                kind = "Regular Meeting"
            upload = _UPLOAD.search(href)
            if not upload:
                continue
            meeting_date = self._date(name, int(upload.group(1)), int(upload.group(2)))
            if meeting_date is None or meeting_date < since.date():
                continue
            if meeting_date in picked:
                continue
            picked[meeting_date] = Document(
                source_url=href,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=meeting_date,
                title=f"{kind} agenda {meeting_date:%m-%d-%Y}",
            )
        docs = sorted(picked.values(), key=lambda d: d.meeting_date, reverse=True)
        return docs

    @staticmethod
    def _date(name: str, upload_year: int, upload_month: int):
        """The prefix is D D M M Y Y on some rows and M M D D Y Y on others.

        Resolve it by choosing the reading whose month matches the upload
        folder; ties and near misses go to the date closest to the upload.
        """
        match = _DATE.match(name)
        if not match:
            return None
        first, second, year = (int(g) for g in match.groups())
        year += upload_year // 100 * 100
        if year > upload_year:
            year = upload_year  # posted early for a late-month meeting
        candidates = []
        for month, day in ((second, first), (first, second)):
            try:
                candidates.append(date(year, month, day))
            except ValueError:
                continue
        if not candidates:
            return None
        exact = [c for c in candidates if c.month == upload_month]
        if exact:
            return exact[0]
        anchor = date(upload_year, upload_month, 1)
        chosen = min(candidates, key=lambda c: abs((c - anchor).days))
        # A January upload whose prefix reads December is the upcoming January
        # meeting; the town posts those notices in January.
        if upload_month == 1 and chosen.month == 12:
            chosen = chosen.replace(year=chosen.year - 1, month=1)
        return chosen

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
