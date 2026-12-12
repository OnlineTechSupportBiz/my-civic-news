# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Peoria (PrimeGov OneMeeting) adapter.

Peoria moved its council agendas to PrimeGov in March 2026:
  https://peoriaaz.primegov.com/public/portal

The public portal is an Angular-ish shell over a small JSON API:

  GET /api/v2/PublicPortal/GetArchivedMeetingYears       -> [2026]
  GET /api/v2/PublicPortal/ListArchivedMeetings?year=Y   -> meetings, each with
                                                            a documentList
  GET /api/Meeting/getcompiledfiledownloadurl?compiledFileId=<doc id>
                                                         -> JSON string, a signed
                                                            blob.core.windows.net
                                                            PDF url

Documents come in compileOutputType 1 (PDF: "Agenda", "Packet", "Minutes") and 3
(HTML renders: "HTML Agenda", "HTML Packet"). The HTML render is the only stable
human page (`/Portal/Meeting?compiledMeetingDocumentFileId=<html doc id>`, the
PDF links are SAS urls that expire), so source_url carries that page and a
`pdf=` query param names the Agenda PDF `fetch()` should download for text.

Packets run ~90MB against a ~3 page agenda, so the agenda is the document and
the packet is only used when a meeting has no agenda.

Council-only: committeeId 1 with the Regular Meeting / Study Session / Community
Facilities Districts / Workshop type ids; Executive Session rows are skipped.
"""
from __future__ import annotations

import logging
import urllib.parse
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

PORTAL = "https://peoriaaz.primegov.com"

# City Council (committeeId 1) meeting types worth a story; Executive Session 95 is not.
COUNCIL_TYPES = {2: "Regular Meeting", 6: "Study Session", 7: "Community Facilities Districts", 8: "Workshop/Retreat"}
COUNCIL_COMMITTEE = 1


class AzPeoriaAdapter(Adapter):
    platform = "peoria"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._base = PORTAL

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent, "Accept": "application/json, text/html;q=0.9"}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=45, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def _years(self, since: datetime) -> list[int]:
        try:
            years = [int(y) for y in self._get(self._base + "/api/v2/PublicPortal/GetArchivedMeetingYears").json()]
        except Exception as exc:  # noqa: BLE001
            log.warning("peoria year list failed: %s", exc)
            return []
        return [y for y in years if y >= since.year]

    def list_new_documents(self, since: datetime) -> list[Document]:
        docs: list[Document] = []
        seen: set[int] = set()
        for year in self._years(since):
            try:
                meetings = self._get(
                    self._base + f"/api/v2/PublicPortal/ListArchivedMeetings?year={year}"
                ).json()
            except Exception as exc:  # noqa: BLE001
                log.warning("peoria listing failed for %s: %s", year, exc)
                continue
            for meeting in meetings:
                if meeting.get("committeeId") != COUNCIL_COMMITTEE:
                    continue
                label = COUNCIL_TYPES.get(meeting.get("meetingTypeId") or 0)
                if not label:
                    continue
                mid = meeting.get("id")
                if mid in seen:
                    continue
                try:
                    md = date.fromisoformat(str(meeting.get("dateTime"))[:10])
                except ValueError:
                    continue
                if md < since.date():
                    continue

                by_name: dict[str, dict] = {}
                for doc in meeting.get("documentList") or []:
                    if doc.get("publishStatus") != 1:
                        continue
                    by_name[str(doc.get("templateName"))] = doc

                html_doc = by_name.get("HTML Agenda") or by_name.get("HTML Packet")
                pdf_doc = by_name.get("Agenda") or by_name.get("Packet")
                if html_doc:
                    url = (
                        f"{self._base}/Portal/Meeting?compiledMeetingDocumentFileId={html_doc['id']}"
                    )
                    if pdf_doc:
                        url += f"&pdf={pdf_doc['id']}"
                elif pdf_doc:
                    url = f"{self._base}/api/Meeting/getcompiledfiledownloadurl?compiledFileId={pdf_doc['id']}"
                else:
                    continue

                seen.add(mid)
                body = f"City Council {label}"
                docs.append(
                    Document(
                        source_url=url,
                        doc_type="agenda",
                        body_name=body,
                        meeting_date=md,
                        title=f"{body} {md.isoformat()}",
                    )
                )
        return docs

    def _blob_url(self, compiled_id: str) -> str | None:
        resp = self._get(
            self._base + f"/api/Meeting/getcompiledfiledownloadurl?compiledFileId={compiled_id}"
        )
        try:
            url = resp.json()
        except ValueError:
            return None
        return url if isinstance(url, str) and url.startswith("http") else None

    @staticmethod
    def _visible_text(page: str) -> str:
        import html as htmlmod
        import re

        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S | re.I)
        text = re.sub(r"<br\s*/?>|</p>|</li>|</h[1-6]>|</tr>", "\n", text, flags=re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = htmlmod.unescape(text)
        text = re.sub(r"[ \t\xa0]+", " ", text)
        return re.sub(r"\n\s*\n+", "\n\n", text).strip()

    def fetch(self, document: Document) -> bytes:
        """The agenda as clean text; the packet PDF when the render is thin.

        There is no agenda PDF on this portal, only an HTML agenda and a ~100MB
        packet, so the HTML render is the document. The packet is the fallback
        for a render that carries almost no text.
        """
        query = urllib.parse.parse_qs(urllib.parse.urlparse(document.source_url).query)
        page = self._get(document.source_url).text
        if "getcompiledfiledownloadurl" not in document.source_url:
            text = self._visible_text(page)
            if len(text) >= 1200:
                return f"City Council meeting, {document.meeting_date.isoformat()}\n\n{text}".encode()
            log.info("peoria thin html for %s, falling back to packet", document.source_url)
        pdf_id = (query.get("pdf") or [""])[0] or (query.get("compiledFileId") or [""])[0]
        blob = self._blob_url(pdf_id) if pdf_id else None
        if blob:
            return self._get(blob).content
        return self._visible_text(page).encode()

    def meeting_date_from_title(self, title: str) -> date | None:
        try:
            return date.fromisoformat(title.rsplit(" ", 1)[-1])
        except ValueError:
            return None
