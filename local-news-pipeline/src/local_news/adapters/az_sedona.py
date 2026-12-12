# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Sedona, AZ - Vision CMS meeting folders under the City Council folder.

Council documents hang off a Vision CMS folder tree whose council branch is
`-folder-930`; every meeting is its own dated folder (`-folder-6196` October 28,
`-folder-6203` November 12) holding one PDF per item:

    2026-10-28 Agenda - Executive Session 1:30 P.M.   /home/showpublisheddocument/...
    2026-10-28 Agenda                                 ...
    2026-10-28 Action Item List                       ...

The council index page is Angular-rendered and serves an empty shell, so the branch
cannot be listed. Meeting folders *do* render server side and their ids are sequential,
so the adapter walks a bounded id range and keeps only folders whose page carries the
council ancestor id `-folder-930` (Board of Adjustment pages carry 1280, the audit
committee 6137, and so on, which is how other bodies are dropped).

Labels are `YYYY-MM-DD <kind>`: an `Agenda Packet` wins, then a plain `Agenda`, then a
`Special Meeting Agenda`, then an `Executive Session Agenda`; a `REVISED` label wins over
the original for the same date. One document per meeting date is stored.

`curl_cffi` with `impersonate="chrome"` carries every request: the host sits behind
Akamai and 403s plain httpx on the `/government/...` tree.

The id range is per year and must be extended as ids advance; set `START_ID`/`END_ID`.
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

ORIGIN = "https://www.sedonaaz.gov"
FOLDER = ORIGIN + "/your-government/meetings-documents/-folder-{}"
COUNCIL_ANCESTOR = "-folder-930"
START_ID = 6140
END_ID = 6250

DOC_RE = re.compile(
    r'(?s)<a[^>]+href="(?P<href>/home/showpublisheddocument/\d+/\d+)"[^>]*>(?P<text>.*?)</a>',
    re.I,
)
DATE_RE = re.compile(r"(?P<y>20\d\d)-(?P<m>\d{2})-(?P<d>\d{2})\b")


def _rank(label: str) -> int:
    low = label.lower()
    if "packet" in low:
        score = 40
    elif "special meeting agenda" in low:
        score = 30
    elif "executive session" in low:
        score = 10
    else:
        score = 20
    if "revised" in low:
        score += 5
    if "cancel" in low:
        score -= 1
    return score


class AzSedonaAdapter(Adapter):
    platform = "sedona"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str, timeout: int = 60):
        return creq.get(url, impersonate="chrome", timeout=timeout)

    def list_new_documents(self, since: datetime) -> list[Document]:
        today = datetime.now().date()
        best: dict[date, tuple[int, Document]] = {}
        for folder_id in range(START_ID, END_ID + 1):
            resp = self._get(FOLDER.format(folder_id))
            if resp.status_code != 200 or COUNCIL_ANCESTOR not in resp.text:
                continue
            date_hint = re.search(r"folder-\d+", resp.text)
            if not date_hint:
                continue
            for match in DOC_RE.finditer(resp.text):
                label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", match.group("text"))).strip()
                if "agenda" not in label.lower():
                    continue
                date_m = DATE_RE.search(label)
                if not date_m:
                    continue
                try:
                    meeting_date = date(
                        int(date_m.group("y")), int(date_m.group("m")), int(date_m.group("d"))
                    )
                except ValueError:
                    continue
                if meeting_date < since.date() or meeting_date > today + timedelta(days=60):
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
                        body_name="City Council",
                        meeting_date=meeting_date,
                        title=label,
                    ),
                )
        return [doc for _score, doc in (best[d] for d in sorted(best))]

    def fetch(self, document: Document) -> bytes:
        resp = self._get(document.source_url, timeout=240)
        resp.raise_for_status()
        return resp.content
