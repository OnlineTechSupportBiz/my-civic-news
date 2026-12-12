# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Shared CivicClerk adapter base.

CivicClerk is used by many cities; each tenant gets its own API host:

    portal: https://{tenant}.portal.civicclerk.com
    api:    https://{tenant}.api.civicclerk.com/v1   (OData)

The tenant is the SPACELESS spelling (``prescottaz``, ``surpriseaz``),
never the hyphenated domain name. ``/Settings/GetIdentityServerConfiguration``
returns 200 only on the correct tenant, and
``https://{tenant}.api.civicclerk.com/swagger/v1/swagger.json`` is public
and lists every route.

Listing: GET /Events/GetEventsList(fromDate='...',toDate='...',categoryIds=[],
        skip=0,sortDescending=true,cursorId=0)
  -> {hasMore, items:[{id, eventName, eventDate, startDateTime, categoryName,
                       agendaId, ...}]}
  cursor = last item id; page size is server-fixed.

Packet: the listing's ``agendaId`` is a MEETING id, NOT a file id — passing it
to GetMeetingFileStream returns an unrelated document. Resolve it:
  GET /Meetings/{agendaId} -> publishedFiles[]
    [{fileId, type: "Agenda"|"Agenda Packet"|"Minutes"|"Action Taken / Other"}]
  pick type "Agenda Packet" (fallback "Agenda"), then
  GET /Meetings/GetMeetingFileStream(fileId=<that fileId>,plainText=false).
Meetings with no published packet (future/unposted) are skipped.

Council-only: the category must mention "city council" and the event name must
mention "city council". Subcommittees, commissions, boards, executive sessions
and cancellations are dropped.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

SKIP_TOKENS = (
    "cancel", "executive session", "subcommittee", "commission",
    "committee", "board", "advisory",
)
# Terms that make a row council business when present in both category and name.
COUNCIL_TOKEN = "city council"


class CivicClerkAdapter(Adapter):
    """Base for CivicClerk tenants; subclasses set tenant/api/portal."""

    platform = "civicclerk"
    tenant = ""
    portal_host = ""
    api_base = ""
    # Optional extra council match rules, e.g. ("voting meeting", "study session")
    extra_council_tokens: tuple[str, ...] = ()
    # Name of the body in the article; cities differ (City Council / Town Council)
    body_label = "City Council"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._api = self.api_base or f"https://{self.tenant}.api.civicclerk.com/v1"
        if self.source_url and "api.civicclerk.com" in self.source_url:
            self._api = self.source_url.rstrip("/")

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent,
                "Accept": "application/json",
                "Referer": f"https://{self.portal_host}/"}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=60)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        items = self._fetch_events(since)
        docs: list[Document] = []
        for it in items:
            name = (it.get("eventName") or "").strip()
            cat = (it.get("categoryName") or "").strip()
            if not self._is_council(name, cat):
                continue
            md = self._parse_date(it.get("startDateTime") or it.get("eventDate"))
            if md is None or md < since.date():
                continue
            agenda_id = it.get("agendaId")
            if not agenda_id:
                continue
            file_id, alt_id = self._packet_file_id(int(agenda_id))
            if not file_id:
                log.info("%s: no published packet for meeting %s (%s)",
                         self.platform, agenda_id, name)
                continue
            stream = (f"{self._api}/Meetings/GetMeetingFileStream"
                      f"(fileId={{fid}},plainText=false)")
            docs.append(Document(
                source_url=stream.format(fid=file_id),
                doc_type="agenda",
                body_name=self.body_label,
                meeting_date=md,
                title=f"{name} - {it.get('eventDate','')}",
                # Used only when the packet is too many pages to extract.
                alt_url=stream.format(fid=alt_id) if alt_id else None,
            ))
        return docs

    def _packet_file_id(self, agenda_id: int) -> tuple[int | None, int | None]:
        """Return (packet file id, plain agenda file id or None)."""
        try:
            data = self._get(f"{self._api}/Meetings/{agenda_id}").json()
        except Exception as exc:  # network/404/JSON -> skip this meeting
            log.warning("%s: meeting %s lookup failed: %s",
                        self.platform, agenda_id, exc)
            return None, None
        files = data.get("publishedFiles") or []
        found: dict[str, int] = {}
        for f in files:
            kind = (f.get("type") or "").strip()
            if kind in ("Agenda", "Agenda Packet") and f.get("fileId"):
                found.setdefault(kind, int(f["fileId"]))
        packet = found.get("Agenda Packet") or found.get("Agenda")
        return packet, found.get("Agenda")


    def _fetch_events(self, since: datetime) -> list[dict]:
        from_date = since.strftime("%Y-%m-%d")
        end_date = datetime.now().strftime("%Y-%m-%d")
        # Meets past the requested end so upcoming packets are included.
        end_date = max(end_date, from_date)
        cursor = 0
        out: list[dict] = []
        for _ in range(40):
            ep = (f"/Events/GetEventsList(fromDate='{from_date}',toDate='{end_date}',"
                  f"categoryIds=[],skip=0,sortDescending=true,cursorId={cursor})")
            d = self._get(self._api + ep).json()
            items = d.get("items", []) or []
            out.extend(items)
            if not d.get("hasMore") or not items:
                break
            last = items[-1].get("id", cursor)
            if last == cursor:
                break
            cursor = last
        return out

    def _is_council(self, name: str, cat: str) -> bool:
        if not name:
            return False
        low_name, low_cat = name.lower(), cat.lower()
        if any(tok in low_name for tok in SKIP_TOKENS):
            return False
        if any(tok in low_cat for tok in SKIP_TOKENS):
            return False
        if COUNCIL_TOKEN in low_cat and COUNCIL_TOKEN in low_name:
            return True
        return any(tok in low_name and tok in low_cat
                   for tok in self.extra_council_tokens)

    @staticmethod
    def _parse_date(s: str | None) -> date | None:
        if not s:
            return None
        s = s.strip()
        for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                pass
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content

    def meeting_date_from_title(self, title: str) -> date | None:
        return self._parse_date(title)
