# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Legistar Web API adapter (City of Yuma), event based.

Yuma runs Legistar **InSite** (the public calendar is `View.ashx?M=IC`, not
`Calendar.aspx`), and its matters carry no attachments, so per-matter
`ViewReport.ashx` PDFs are useless: `GID=485` is Phoenix's report template and
against a Yuma matter id it renders an unrelated 2017 Phoenix report. The
documents that do carry the item text are the **event agenda files**:

    GET /v1/yuma-az/Events?$filter=EventBodyId eq <body> and EventDate ge ...
    -> EventAgendaFile is a plain PDF on yuma-az.legistar1.com

So a document is an event with an agenda file, one per council meeting.
Bodies: "City Council Meeting" (138), "City Council Worksession" (172),
"City Council Citizen's Forum" (183). Events with no agenda file yet are
skipped; they gain one as the meeting approaches.
"""
from __future__ import annotations

import logging
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

BODY_IDS = [(138, "City Council Meeting"), (172, "City Council Worksession"), (183, "City Council Citizen's Forum")]


class AzYumaAdapter(Adapter):
    platform = "yuma"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        slug = (self.source_url or "yuma-az").rstrip("/").split("/")[-1]
        self._client = slug
        self._api = f"https://webapi.legistar.com/v1/{slug}"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent, "Accept": "application/json"}

    def _bodies(self) -> list[tuple[int, str]]:
        try:
            resp = httpx.get(f"{self._api}/Bodies", headers=self._headers(), timeout=30)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            log.warning("legistar yuma bodies failed: %s", exc)
            return BODY_IDS
        out = [
            (b["BodyId"], b["BodyName"])
            for b in resp.json()
            if "city council" in (b.get("BodyName") or "").lower()
        ]
        return out or BODY_IDS

    def _events(self, body_id: int, since: datetime) -> list[dict]:
        params = {
            "$filter": f"EventBodyId eq {body_id} and EventDate ge datetime'{since.strftime('%Y-%m-%d')}'",
            "$orderby": "EventDate desc",
            "$top": "25",
        }
        try:
            resp = httpx.get(f"{self._api}/Events", headers=self._headers(), params=params, timeout=30)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            log.warning("legistar yuma events failed for body %s: %s", body_id, exc)
            return []
        return resp.json()

    def list_new_documents(self, since: datetime) -> list[Document]:
        docs: list[Document] = []
        seen: set[int] = set()
        for body_id, body_name in self._bodies():
            for event in self._events(body_id, since):
                url = event.get("EventAgendaFile")
                event_id = event.get("EventId")
                if not url or event_id in seen:
                    continue
                try:
                    meeting_date = date.fromisoformat(str(event.get("EventDate"))[:10])
                except ValueError:
                    continue
                seen.add(event_id)
                label = event.get("EventBodyName") or body_name
                # Two events can share a date (a 3pm special beside the 5:30
                # regular), so the comment and start time keep them apart.
                comment = (event.get("EventComment") or "").strip()
                if comment and "council" in comment.lower():
                    label = comment
                elif comment:
                    label = f"{label} ({comment})"
                docs.append(
                    Document(
                        source_url=url,
                        doc_type="agenda",
                        body_name=label,
                        meeting_date=meeting_date,
                        title=f"{label} {meeting_date.isoformat()} {event.get('EventTime') or ''}".strip(),
                    )
                )
        return docs

    def fetch(self, document: Document) -> bytes:
        resp = httpx.get(
            document.source_url,
            headers={"User-Agent": settings.user_agent},
            timeout=90,
            follow_redirects=True,
        )
        resp.raise_for_status()
        return resp.content
