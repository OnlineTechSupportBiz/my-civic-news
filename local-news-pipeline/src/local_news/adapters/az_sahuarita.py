# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Sahuarita (eSCRIBE) adapter.

Source: https://pub-sahuarita.escribemeetings.com/meetingscalendarview.aspx?Expanded=Town+Council+Meeting&FillWidth=1
Calendar JSON: POST /MeetingsCalendarView.aspx/GetCalendarMeetings?Expanded=...
  body {"calendarStartDate":"2026-08-01T00:00:00","calendarEndDate":"2026-12-31T00:00:00"}
  returns {"d":[{"ID":..., "MeetingName":"Town Council Meeting",
                 "StartDate":"2026/11/09 18:00:00",
                 "MeetingType":"Town Council Meeting",
                 "MeetingDocumentLink":[{"Url":"/FileStream.ashx?DocumentId=12038", ...}]}]}
Agenda PDF: /FileStream.ashx?DocumentId=NNNN  (age PDFs; needs Referer)
Meeting page: /Meeting.aspx?Agenda=Agenda&Id=<guid>

Council-only: MeetingType == "Town Council Meeting" (virtual "Town Council Meeting
- Canceled" rows have HasAgenda=false and no document, and are skipped).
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


class AzSahuaritaAdapter(Adapter):
    platform = "sahuarita"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        default = "https://pub-sahuarita.escribemeetings.com/meetingscalendarview.aspx?Expanded=Town+Council+Meeting&FillWidth=1"
        self._base = self.source_url or default
        self._host = "https://pub-sahuarita.escribemeetings.com"
        self._client: httpx.Client | None = None

    _CALENDAR_URL = "https://pub-sahuarita.escribemeetings.com/meetingscalendarview.aspx?Expanded=Town+Council+Meeting&FillWidth=1"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent,
                "Referer": self._CALENDAR_URL}

    def _get(self, url: str) -> httpx.Response:
        # Prime the session with a cookie by visiting the calendar (FileStream
        # 403s without it even with the right Referer).
        if self._client is None:
            self._client = httpx.Client(headers=self._headers(), timeout=60)
            try:
                self._client.get(self._CALENDAR_URL)
            except Exception:
                pass
        resp = self._client.get(url, headers=self._headers(), follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        url = self._base.split("?")[0].replace(
            "/meetingscalendarview.aspx",
            "/MeetingsCalendarView.aspx/GetCalendarMeetings",
        )
        if "Expanded=" in self._base:
            url += "?" + self._base.split("?", 1)[1]
        payload = {
            "calendarStartDate": since.strftime("%Y-%m-%dT%H:%M:%S"),
            "calendarEndDate": "2026-12-31T00:00:00",
        }
        resp = httpx.post(url, headers={**self._headers(), "Content-Type": "application/json; charset=utf-8"},
                          json=payload, timeout=60)
        resp.raise_for_status()
        events = resp.json().get("d", [])
        docs: list[Document] = []
        for ev in events:
            name = (ev.get("MeetingName") or "").strip()
            mtype = (ev.get("MeetingType") or "").strip()
            if not self._is_council(name, mtype):
                continue
            md = self._parse_date(ev.get("StartDate"))
            if md is None or md < since.date():
                continue
            link = self._agenda_url(ev)
            if not link:
                continue
            docs.append(Document(
                source_url=link,
                doc_type="agenda",
                body_name="Town Council",
                meeting_date=md,
                title=f"{name} - {ev.get('FormattedStart','')}",
            ))
        return docs

    @staticmethod
    def _is_council(name: str, mtype: str) -> bool:
        low = f"{name} {mtype}".lower()
        if "canceled" in low or "cancelled" in low:
            return False
        return "town council" in low

    @staticmethod
    def _parse_date(s: str | None) -> date | None:
        if not s:
            return None
        s = s.strip()
        for fmt in ("%Y/%m/%d %H:%M:%S", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                pass
        m = re.search(r"(\d{4})/(\d{2})/(\d{2})", s)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return None

    def _agenda_url(self, ev: dict) -> str | None:
        for link in ev.get("MeetingDocumentLink", []) or []:
            if (link.get("Type") or "").lower() not in ("agenda",):
                continue
            rel = link.get("Url") or ""
            if not rel:
                continue
            if rel.startswith("http"):
                return rel
            return f"{self._host}{rel}" if rel.startswith("/") else f"{self._host}/{rel}"
        return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content

    def meeting_date_from_title(self, title: str) -> date | None:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", title)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return None
