# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Willcox, AZ — static council PDFs on the city WordPress site.

Source: https://willcox.az.gov/city-council-meetings-agendas-resolutions-1

Every file is ``/s/YYYY-MM-DD-<label>.pdf`` where label distinguishes the
Agenda from the Council Packet and from the noise (Quorum Notices,
Cancellation Notices, Minutes, Resolutions, Ordinances, Statement of Legal
Actions). Only agenda/packet files are taken. One document is kept per date:
the packet outranks the agenda and a later revision outranks the plain file,
because the packet is the record. The plain agenda rides along as ``alt_url``
so the size gate can drop back to it.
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

_LIST = "https://willcox.az.gov/city-council-meetings-agendas-resolutions-1"
_FILE = re.compile(r'href="(/s/(\d{4})-(\d{2})-(\d{2})-([^"]+?)\.pdf)"', re.I)
_SKIP = ("work-session", "cancel", "quorum", "minutes", "resolution", "ordinance",
         "statement-of-legal", "budget", "public-hearing", "fee", "proposal", "notice")


class AzWillcoxAdapter(Adapter):
    platform = "willcox"

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers={"User-Agent": settings.user_agent},
                         timeout=120, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(_LIST).text
        picked: dict[date, tuple[int, Document]] = {}
        agendas: dict[date, str] = {}
        for href, year, month, day, label in _FILE.findall(page):
            label_low = label.lower()
            if any(tok in label_low for tok in _SKIP):
                continue
            is_packet = "packet" in label_low
            if not is_packet and "agenda" not in label_low:
                continue
            try:
                meeting_date = date(int(year), int(month), int(day))
            except ValueError:
                continue
            if meeting_date < since.date():
                continue
            rank = (4 if is_packet else 0) + (
                2 if re.search(r"amended|revised|2nd", label_low) else 0)
            full = "https://willcox.az.gov" + html.unescape(href)
            doc = Document(
                source_url=full,
                doc_type="agenda",
                body_name="City Council",
                meeting_date=meeting_date,
                title=f"City Council {meeting_date:%m-%d-%Y}",
            )
            if not is_packet:
                agendas[meeting_date] = full
            current = picked.get(meeting_date)
            if current is None or rank >= current[0]:
                picked[meeting_date] = (rank, doc)
        docs = [doc for _, doc in picked.values()]
        for doc in docs:
            agenda = agendas.get(doc.meeting_date)
            if agenda and agenda != doc.source_url:
                doc.alt_url = agenda  # short agenda for the size-gate fallback
        return sorted(docs, key=lambda d: d.meeting_date, reverse=True)

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
