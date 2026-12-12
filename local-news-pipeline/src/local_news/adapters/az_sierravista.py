# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Sierra Vista, AZ - Vision CMS document folders behind Akamai.

The city publishes one document folder per meeting, and each folder holds the agenda
plus every staff item as a separate PDF:

    -folder-981   Item 1 Agenda Regular Meeting 08-13-26   /home/showpublisheddocument/16154/...
                  Item 2.1 07-07-26 Work Session Minutes   ...
                  Item 3 Ord. 2026-005 FY27 Property Tax Levy

The city council index (`-folder-115` -> `-folder-121` Meeting Agendas -> `-folder-958`
2026) is Angular-rendered and serves an empty shell, so the year folder cannot be
listed. The meeting folders themselves *do* render server side, and their ids are
sequential and grow about two per month (967 = Jan 8, 987 = Nov 12, 2026), so the
adapter walks a bounded id range and keeps any folder whose documents include an
`Item 1 Agenda` file with a date inside the window. That self-selects council meetings
and ignores the empty folders and the work-session folders.

Only the agenda is stored, not the item PDFs: it is a real text PDF of one or two pages
naming each ordinance, resolution and contract, and it is what the other adapters get
from an agenda.

The site sits behind Akamai and 403s plain httpx, including for `showpublisheddocument`,
so every request uses `curl_cffi` with `impersonate="chrome"`.

The id range is per year and must be extended when id 1000 is passed; set it with
`START_ID`/`END_ID` below.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, timedelta

from curl_cffi import requests as creq

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

ORIGIN = "https://www.sierravistaaz.gov"
FOLDER = ORIGIN + "/government/city-council/council-documents/-folder-{}"
START_ID = 960
END_ID = 1010

DOC_RE = re.compile(
    r'(?s)<a[^>]+href="(?P<href>/home/showpublisheddocument/\d+/\d+)"[^>]*>(?P<text>.*?)</a>',
    re.I,
)
AGENDA_RE = re.compile(r"^item\s*1\b.*?agenda", re.I)
DATE_RE = re.compile(r"(?P<m>\d{1,2})[-.](?P<d>\d{1,2})[-.](?P<y>\d{2})\b")


class AzSierraVistaAdapter(Adapter):
    platform = "sierra-vista"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str, timeout: int = 60):
        return creq.get(url, impersonate="chrome", timeout=timeout)

    def list_new_documents(self, since: datetime) -> list[Document]:
        today = datetime.now().date()
        by_date: dict[date, Document] = {}
        for folder_id in range(START_ID, END_ID + 1):
            resp = self._get(FOLDER.format(folder_id))
            if resp.status_code != 200:
                continue
            for match in DOC_RE.finditer(resp.text):
                label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", match.group("text"))).strip()
                if not AGENDA_RE.match(label):
                    continue
                date_m = DATE_RE.search(label)
                if not date_m:
                    log.info("sierra-vista: no date in %r", label)
                    continue
                try:
                    meeting_date = date(
                        2000 + int(date_m.group("y")),
                        int(date_m.group("m")),
                        int(date_m.group("d")),
                    )
                except ValueError:
                    continue
                if meeting_date < since.date() or meeting_date > today + timedelta(days=60):
                    continue
                if meeting_date in by_date:
                    continue
                by_date[meeting_date] = Document(
                    source_url=ORIGIN + match.group("href"),
                    doc_type="agenda",
                    body_name="City Council",
                    meeting_date=meeting_date,
                    title=label,
                )
        return [by_date[d] for d in sorted(by_date)]

    def fetch(self, document: Document) -> bytes:
        resp = self._get(document.source_url, timeout=240)
        resp.raise_for_status()
        return resp.content
