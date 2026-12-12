# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Prescott Valley, AZ — static agenda table adapter.

Source: https://www.prescottvalley-az.gov/government/town_council/meeting_agendas_minutes.php

One table row per meeting: ``MM/DD/YY <title>`` in the first cell, then
``Agenda`` / ``Packet`` / ``Minutes`` / ``Video`` links. The agenda PDF is
small and is what gets fetched; the packet stays on ``Document.alt_url`` so the
oversize fallback can reach the full backup material.

Council rows are the ones labelled ``Town Council ...`` (Regular, Special,
Study Session, and the joint P&Z Study Session). Cancellations and
"Meeting Not Held" rows drop out.
"""
from __future__ import annotations

import html
import re
import urllib.parse
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

_ROW = re.compile(r"<tr\b[^>]*>(.*?)</tr\s*>", re.S)
_CELL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_HREF = re.compile(r'<a[^>]+href="([^"]+)"[^>]*>\s*([^<]*)</a>', re.I)
_DATE = re.compile(r"^\s*(\d{2})/(\d{2})/(\d{2})\s+(.+)$")


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


class AzPrescottValleyAdapter(Adapter):
    platform = "prescott-valley"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._list_url = (self.source_url or
                          "https://www.prescottvalley-az.gov/government/"
                          "town_council/meeting_agendas_minutes.php")
        # Document hrefs are site-root relative ("Documents/Government/..."),
        # so they must resolve against the origin, not the page path.
        self._asset_base = "https://www.prescottvalley-az.gov/"

    def list_new_documents(self, since: datetime) -> list[Document]:
        resp = httpx.get(self._list_url, timeout=60, follow_redirects=True,
                         headers={"User-Agent": settings.user_agent})
        resp.raise_for_status()
        docs: list[Document] = []
        seen: set[tuple[date, str]] = set()
        for block in _ROW.findall(resp.text):
            cells = _CELL.findall(block)
            if not cells:
                continue
            m = _DATE.match(_text(cells[0]))
            if not m:
                continue
            md = self._date(m)
            if md is None or md < since.date():
                continue
            title = m.group(4)
            low = title.lower()
            if "town council" not in low or "cancelled" in low or "not held" in low:
                continue
            links = [(urllib.parse.urljoin(self._asset_base, html.unescape(h)), t.strip().lower())
                     for h, t in _HREF.findall(block)]
            agenda = next((h for h, t in links if t == "agenda"), None)
            if not agenda:
                continue
            key = (md, agenda)
            if key in seen:
                continue
            seen.add(key)
            packet = next((h for h, t in links if t == "packet"), None)
            docs.append(
                Document(
                    source_url=agenda,
                    doc_type="agenda",
                    body_name="Town Council",
                    meeting_date=md,
                    title=f"{title} — {md.strftime('%B %-d, %Y')}",
                    alt_url=packet,
                )
            )
        docs.sort(key=lambda d: d.meeting_date, reverse=True)
        return docs

    @staticmethod
    def _date(m: re.Match) -> date | None:
        try:
            return date(2000 + int(m.group(3)), int(m.group(1)), int(m.group(2)))
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        resp = httpx.get(document.source_url, timeout=180, follow_redirects=True,
                         headers={"User-Agent": settings.user_agent})
        resp.raise_for_status()
        return resp.content
