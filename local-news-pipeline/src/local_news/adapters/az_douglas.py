# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Douglas, AZ — Municode Meetings adapter.

The city's CivicEngage AgendaCenter (``https://www.douglasaz.gov/agendacenter``)
lists the meetings, but every ``ViewFile/Agenda/_MMDDYYYY-NNN`` PDF is a
one-page stub holding a single Municode link, so the text has to be read from
the real source:

  POST https://meetings.municode.com/api/publicMeetings/list
       {displayClientCode: DOUGLASAZ, meetingDateFrom, meetingDateTo}

That returns per-meeting ``agenda`` and ``packet`` download URLs
(``/d/f?u=<blob>`` proxies) with the meeting type and date. Only ``Regular
Meeting`` and ``Special Meeting`` rows are council business; boards and the IDA
drop out. Duplicate rows for the same date and type (amended/addendum copies)
collapse to the first.

The AgendaCenter URL stays in ``source_url`` for the city-facing citation only.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

_API = "https://meetings.municode.com/api/publicMeetings/list"
_REFERER = "https://meetings.municode.com/MeetingsPage/index?clientCode=DOUGLASAZ"
COUNCIL = ("regular meeting", "special meeting")


class AzDouglasAdapter(Adapter):
    platform = "douglas"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url or "https://www.douglasaz.gov/agendacenter")
        self._list_url = (source_url or
                          "https://www.douglasaz.gov/agendacenter").rstrip("/")

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent, "Referer": _REFERER}

    def list_new_documents(self, since: datetime) -> list[Document]:
        payload = {
            "displayClientCode": "DOUGLASAZ",
            "isDraft": False,
            "meetingDateFrom": since.date().isoformat(),
            "meetingDateTo": (date.today() + timedelta(days=45)).isoformat(),
        }
        resp = httpx.post(_API, json=payload, timeout=90, headers=self._headers())
        resp.raise_for_status()
        docs: list[Document] = []
        seen: set[tuple[date, str]] = set()
        for row in resp.json():
            kind = (row.get("meetingType") or "").strip()
            if kind.lower() not in COUNCIL:
                continue
            md = self._parse_date(row.get("date") or "")
            agenda = row.get("agenda")
            if md is None or md < since.date() or not agenda:
                continue
            key = (md, kind)
            if key in seen:
                continue
            seen.add(key)
            docs.append(
                Document(
                    source_url=agenda,
                    doc_type="agenda",
                    body_name=kind,
                    meeting_date=md,
                    title=f"{kind} — {md.strftime('%B %-d, %Y')}",
                    alt_url=row.get("packet"),
                )
            )
        docs.sort(key=lambda d: d.meeting_date, reverse=True)
        return docs

    @staticmethod
    def _parse_date(text: str) -> date | None:
        m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", text.strip())
        if not m:
            return None
        try:
            return date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        resp = httpx.get(document.source_url, timeout=180, follow_redirects=True,
                         headers={"User-Agent": settings.user_agent})
        resp.raise_for_status()
        return resp.content
