# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Kearny / Springerville, AZ — towncloud.io agenda portal.

Platform shape (Rails, server-side DataTables):

* ``GET /go/{tenant}/agendas`` renders the portal and carries the CSRF meta tag;
* ``POST /go/{tenant}/table_data`` with the column map returns JSON rows
  ``{name, meeting_date: "November  9, 2026 at 7:00pm", agenda_pdf,
  minutes_pdf, agenda_packets}`` where each cell is an anchor whose href is
  ``/go/{tenant}/agendas/{id}/{pdf_packet|PDF}/get_agenda_document_link``;
* those links 302 to an S3 PDF, so ``fetch`` follows the redirect.

The packet (`pdf_packet`) is the document; the plain agenda (`PDF`) is kept as
``alt_url`` so the size gate can fall back to it. Only Town Council meetings
are taken — work sessions and bare hearing notices are dropped.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime

from curl_cffi import requests as rs

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_HOST = "https://towncloud.io"
_COLUMNS = ("name", "meeting_date", "agenda_pdf", "minutes_pdf", "agenda_packets")
_HREF = re.compile(r'href="([^"]+)"')
_DATE = re.compile(r"([A-Z][a-z]+)\s+(\d{1,2}),\s+(\d{4})")
_MONTHS = {m: i for i, m in enumerate(
    ("January February March April May June July August September October November December").split(), 1)}

COUNCIL = ("town council",)
SKIP = ("work session", "notice of public hearing")


class AzKearnyAdapter(Adapter):
    platform = "kearny"
    tenant = "kearny-az"
    body_label = "Town Council"

    def _session(self) -> tuple[rs.Session, str]:
        session = rs.Session(impersonate="chrome")
        page = session.get(f"{_HOST}/go/{self.tenant}/agendas", timeout=60, verify=False)
        page.raise_for_status()
        token = re.search(r'name="csrf-token" content="([^"]+)"', page.text)
        return session, (token.group(1) if token else "")

    def list_new_documents(self, since: datetime) -> list[Document]:
        session, token = self._session()
        form: dict[str, object] = {"draw": 1, "start": 0, "length": 200, "search[value]": ""}
        for i, column in enumerate(_COLUMNS):
            form[f"columns[{i}][data]"] = column
        resp = session.post(
            f"{_HOST}/go/{self.tenant}/table_data", data=form,
            headers={"X-CSRF-Token": token, "X-Requested-With": "XMLHttpRequest",
                     "Accept": "application/json",
                     "Referer": f"{_HOST}/go/{self.tenant}/agendas"},
            timeout=90, verify=False)
        resp.raise_for_status()

        docs: list[Document] = []
        for row in resp.json().get("data", []):
            name = (row.get("name") or "").strip()
            low = name.lower()
            if not any(tok in low for tok in COUNCIL) or any(tok in low for tok in SKIP):
                continue
            meeting_date = self._date(row.get("meeting_date") or "")
            if meeting_date is None or meeting_date < since.date():
                continue
            packet = self._href(row.get("agenda_packets") or "")
            agenda = self._href(row.get("agenda_pdf") or "")
            if not packet and not agenda:
                continue
            docs.append(Document(
                source_url=_HOST + (packet or agenda),
                alt_url=(_HOST + agenda) if (packet and agenda) else None,
                doc_type="agenda",
                body_name=self.body_label,
                meeting_date=meeting_date,
                title=name,
            ))
        docs.sort(key=lambda d: d.meeting_date, reverse=True)
        return docs

    @staticmethod
    def _href(cell: str) -> str:
        match = _HREF.search(cell)
        return match.group(1) if match else ""

    @staticmethod
    def _date(text: str):
        from datetime import date

        match = _DATE.search(text)
        if not match or match.group(1) not in _MONTHS:
            return None
        try:
            return date(int(match.group(3)), _MONTHS[match.group(1)], int(match.group(2)))
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        session, _ = self._session()
        resp = session.get(document.source_url, timeout=180, verify=False, allow_redirects=True)
        resp.raise_for_status()
        if resp.content[:5] != b"%PDF-":
            log.warning("%s: not a PDF (%d bytes, %s)", self.platform,
                        len(resp.content), resp.headers.get("content-type"))
        return resp.content


URL_HINT = settings  # keep flake8 quiet about the unused import in some builds
