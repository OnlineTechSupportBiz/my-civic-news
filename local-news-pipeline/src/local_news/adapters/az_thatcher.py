# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Thatcher, AZ - Vision CMS council agendas by year.

The tree is `-folder-16` (Agendas & Minutes) -> `-folder-20` (Town Council) ->
`-folder-66` (Agendas) -> one folder per year (`-folder-131` for 2026). The year folder
renders server side and lists one row per meeting:

    2026-11-16 Town Council Agenda          /home/showpublisheddocument/2819/...
    2026-11-02 Town Council Work Session    ...
    2026-08-17 Notice of Quorum             ...

Only `Town Council Agenda` rows are kept; a `Work Session` ranks lower for the same date,
and `Notice of Quorum`, minutes and cancelled notices are skipped. The year folders are
resolved from the agendas folder at list time, so no ids are hardcoded and next year
needs no change: the folder whose label matches the meeting year is used, and the
previous year is also read when the window starts in it.

`curl_cffi` with `impersonate="chrome"` carries every request; the host 403s plain httpx.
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

ORIGIN = "https://www.thatcher.az.gov"
AGENDAS_FOLDER = ORIGIN + "/government/agendas/-folder-66"

FOLDER_RE = re.compile(
    r'(?s)<a[^>]+href="(?P<href>[^"]*-folder-(?P<id>\d+))"[^>]*>(?P<text>.*?)</a>'
)
DOC_RE = re.compile(
    r'(?s)<a[^>]+href="(?P<href>/home/showpublisheddocument/\d+(?:/\d+)?)"[^>]*>(?P<text>.*?)</a>',
    re.I,
)
DATE_RE = re.compile(r"(?P<y>20\d\d)-(?P<m>\d{2})-(?P<d>\d{2})\b")


def _rank(label: str) -> int:
    low = label.lower()
    if "work session" in low:
        return 10
    if "revised" in low or "amended" in low:
        return 30
    return 20


class AzThatcherAdapter(Adapter):
    platform = "thatcher"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str, timeout: int = 60):
        return creq.get(url, impersonate="chrome", timeout=timeout)

    def _year_folders(self, years: set[int]) -> dict[int, str]:
        resp = self._get(AGENDAS_FOLDER)
        resp.raise_for_status()
        found: dict[int, str] = {}
        for match in FOLDER_RE.finditer(resp.text):
            label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", match.group("text"))).strip()
            if label.isdigit() and int(label) in years:
                found[int(label)] = ORIGIN + match.group("href")
        return found

    def list_new_documents(self, since: datetime) -> list[Document]:
        today = datetime.now().date()
        horizon = today + timedelta(days=60)
        years = {since.year, today.year}
        best: dict[date, tuple[int, Document]] = {}
        for year, url in self._year_folders(years).items():
            resp = self._get(url)
            if resp.status_code != 200:
                log.info("thatcher: %s returned %s", url, resp.status_code)
                continue
            for match in DOC_RE.finditer(resp.text):
                label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", match.group("text"))).strip()
                low = label.lower()
                if "town council" not in low or ("agenda" not in low and "work session" not in low):
                    continue
                if "notice" in low or "cancel" in low:
                    continue
                date_m = DATE_RE.search(label)
                if not date_m:
                    log.info("thatcher: no date in %r", label)
                    continue
                try:
                    meeting_date = date(
                        int(date_m.group("y")), int(date_m.group("m")), int(date_m.group("d"))
                    )
                except ValueError:
                    continue
                if meeting_date < since.date() or meeting_date > horizon:
                    continue
                score = _rank(label)
                current = best.get(meeting_date)
                if current and current[0] >= score:
                    continue
                best[meeting_date] = (
                    score,
                    Document(
                        source_url=ORIGIN + match.group("href"),
                        doc_type="agenda",
                        body_name="Town Council",
                        meeting_date=meeting_date,
                        title=label,
                    ),
                )
        return [doc for _score, doc in (best[d] for d in sorted(best))]

    def fetch(self, document: Document) -> bytes:
        resp = self._get(document.source_url, timeout=240)
        resp.raise_for_status()
        return resp.content
