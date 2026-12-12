# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Legistar Web API adapter (Lake Havasu City), event based.

Lake Havasu publishes through Legistar (calendar at
`lakehavasucity.legistar.com/Calendar.aspx`, API client `lakehavasucity`). The
agenda text lives in the event agenda files:

    GET /v1/lakehavasucity/Events?$filter=EventBodyId eq <body> and EventDate ge ...
    -> EventAgendaFile is a PDF on legistar1.granicus.com

Those are text PDFs (about 3 pages, 7k characters), not scans.

Bodies are fixed here rather than discovered: a "city council" substring match
also catches "Tri-City Council", which is a different body. Council meetings sit
under 138 (Regular), 171 (Work Session) and 172 (Special Meeting).

Events under body 138 also carry Executive Session rows. Those meet in private
and post no public agenda items, so they are dropped. Canceled meetings are
dropped too: their agenda file is the one posted before the cancellation, and it
would read as a meeting that is still going to happen.
"""
from __future__ import annotations

import logging
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

BODY_IDS = [(138, "City Council"), (171, "City Council Work Session"), (172, "City Council Special Meeting")]
SKIP_WORDS = ("executive session", "canceled", "cancelled")


class AzLakeHavasuAdapter(Adapter):
    platform = "lake-havasu-city"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        slug = (self.source_url or "lakehavasucity").rstrip("/").split("/")[-1]
        self._client = slug
        self._api = f"https://webapi.legistar.com/v1/{slug}"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent, "Accept": "application/json"}

    def _events(self, body_id: int, since: datetime) -> list[dict]:
        params = {
            "$filter": f"EventBodyId eq {body_id} and EventDate ge datetime'{since.strftime('%Y-%m-%d')}'",
            "$orderby": "EventDate desc",
            "$top": "40",
        }
        try:
            resp = httpx.get(f"{self._api}/Events", headers=self._headers(), params=params, timeout=45)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            log.warning("legistar lake-havasu events failed for body %s: %s", body_id, exc)
            return []
        return resp.json()

    def list_new_documents(self, since: datetime) -> list[Document]:
        docs: list[Document] = []
        seen: set[int] = set()
        for body_id, body_name in BODY_IDS:
            for event in self._events(body_id, since):
                url = event.get("EventAgendaFile")
                event_id = event.get("EventId")
                if not url or event_id in seen:
                    continue
                comment = (event.get("EventComment") or "").strip()
                low = comment.lower()
                if any(word in low for word in SKIP_WORDS):
                    continue
                try:
                    meeting_date = date.fromisoformat(str(event.get("EventDate"))[:10])
                except ValueError:
                    continue
                seen.add(event_id)
                label = body_name
                if comment and comment.lower() not in body_name.lower():
                    label = f"{body_name} ({comment})"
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
            timeout=180,
            follow_redirects=True,
        )
        resp.raise_for_status()
        return resp.content
