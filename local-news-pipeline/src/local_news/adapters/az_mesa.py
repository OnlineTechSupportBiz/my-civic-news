# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Legistar Web API adapter (City of Mesa), meeting-agenda based.

Mesa's council items each carry a docx Council Report on
`legistar1.granicus.com/Mesa/attachments/`, but those are frequently exhibits,
liquor applications or sheets of statistics, and the per-matter
`ViewReport.ashx` route is tenant specific (`GID=485` is Phoenix's template).
So this adapter works from the meetings themselves: the published meeting agenda
PDF (`EventAgendaFile`) of every City Council and City Council Study Session,
dated from the calendar's `EventDate`. The agenda is the document the city posts
before the meeting, and it states its own date, so the story's meeting date is
checkable.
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

TENANT = "mesa"
API = f"https://webapi.legistar.com/v1/{TENANT}"

# Council business only; boards and commissions are a separate concern.
COUNCIL_BODIES = {
    "city council",
    "city council study session",
    "city council strategic planning session",
}

# The agenda header carries the meeting date, e.g. "November 16, 2026".
_DATE = re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b")
_MONTHS = ("january", "february", "march", "april", "may", "june", "july",
           "august", "september", "october", "november", "december")


class AzMesaAdapter(Adapter):
    platform = "mesa"

    # Bounds so one busy agenda cannot turn into a 300 MB download: the agenda's
    # own items first, the first documents behind each, then stop at a page cap.
    max_items = 24
    max_docs_per_item = 2
    max_pages = 150
    max_bytes = 40 * 1024 * 1024

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        slug = (self.source_url or TENANT).rstrip("/").split("/")[-1] or TENANT
        self.api = f"https://webapi.legistar.com/v1/{slug}"

    def _headers(self, accept: str = "application/json") -> dict:
        return {"User-Agent": settings.user_agent, "Accept": accept}

    # ------------------------------------------------------------------ listing

    def list_new_documents(self, since: datetime) -> list[Document]:
        params = {
            "$filter": f"EventDate ge datetime'{since.date().isoformat()}'",
            "$orderby": "EventDate",
        }
        try:
            resp = httpx.get(f"{self.api}/Events", headers=self._headers(),
                             params=params, timeout=60)
            resp.raise_for_status()
            events = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("mesa: events unavailable (%s)", exc)
            return []

        documents: list[Document] = []
        seen: set[str] = set()
        for event in events:
            body = (event.get("EventBodyName") or "").strip()
            agenda = event.get("EventAgendaFile")
            stamp = (event.get("EventDate") or "")[:10]
            if body.lower() not in COUNCIL_BODIES or not agenda or not stamp:
                continue
            if agenda in seen:
                continue
            try:
                meeting_date = date.fromisoformat(stamp)
            except ValueError:
                continue
            seen.add(agenda)
            documents.append(
                Document(
                    source_url=agenda,
                    doc_type="agenda",
                    body_name=body,
                    meeting_date=meeting_date,
                    title=(f"{body} agenda, {meeting_date.strftime('%B')} "
                           f"{meeting_date.day}, {meeting_date.year}"),
                )
            )
        return documents

    # ------------------------------------------------------------------ fetching

    def fetch(self, document: Document) -> bytes:
        """The agenda plus the documents each agenda item links to.

        The agenda is an outline: every item links to its own legislation page, and
        that page carries the staff reports and exhibits the item is about. Without
        them there is only a one-line title to write from, so they are downloaded and
        merged behind the agenda, one request at a time.
        """
        agenda = self._get(document.source_url)
        if not agenda:
            return b""

        parts = [agenda]
        pages = _page_count(agenda)
        linked: list[str] = []
        for link in self._item_links(agenda)[: self.max_items]:
            if pages >= self.max_pages:
                break
            for url in self._document_links(link)[: self.max_docs_per_item]:
                if pages >= self.max_pages:
                    break
                raw = self._get(url, accept="application/pdf,*/*")
                count = _page_count(raw)
                if not count:
                    continue
                parts.append(raw)
                pages += count
                linked.append(url)
        document.extra_sources = linked
        if len(parts) == 1:
            return agenda
        log.info("mesa: %s merged with %d linked document(s), %d pages",
                 document.source_url.rsplit("/", 1)[-1], len(parts) - 1, pages)
        return _merge(parts)

    def _get(self, url: str, accept: str = "application/pdf,*/*") -> bytes:
        """Streamed download with a size cap and a stall timeout.

        Legistar sometimes trickles a multi-megabyte attachment for many minutes, so
        a silent read for 60 seconds abandons it rather than holding up the meeting.
        """
        for attempt in range(3):
            try:
                with httpx.stream("GET", url, headers=self._headers(accept),
                                  timeout=httpx.Timeout(30.0, read=60.0),
                                  follow_redirects=True) as resp:
                    resp.raise_for_status()
                    buf = bytearray()
                    for chunk in resp.iter_bytes(65536):
                        buf += chunk
                        if len(buf) > self.max_bytes:
                            log.info("mesa: %s over %dMB, truncated", url[:90],
                                     self.max_bytes // 1024 // 1024)
                            break
                    return bytes(buf)
            except httpx.HTTPError as exc:
                if attempt == 2:
                    log.info("mesa: fetch failed %s (%s)", url[:100], exc)
                    return b""
        return b""

    @staticmethod
    def _item_links(agenda: bytes) -> list[str]:
        """Legislation pages linked from the agenda's items."""
        import pymupdf

        found: list[str] = []
        try:
            with pymupdf.open(stream=agenda, filetype="pdf") as doc:
                for page in doc:
                    for link in page.get_links():
                        uri = link.get("uri") or ""
                        if "matter.aspx" in uri or "LegislationDetail" in uri:
                            if uri not in found:
                                found.append(uri)
        except Exception as exc:
            log.debug("mesa: agenda links failed: %s", exc)
        return found

    def _document_links(self, page_url: str) -> list[str]:
        """Attachment documents on a legislation page (View.ashx?M=F links)."""
        import re

        html = self._get(page_url, accept="text/html,*/*")
        if not html:
            return []
        text = html.decode("utf-8", "ignore")
        urls: list[str] = []
        for href in re.findall(r'href="([^"]*View\.ashx[^"]*)"', text):
            href = href.replace("&amp;", "&")
            if "M=F" not in href:
                continue
            full = href if href.startswith("http") else "https://mesa.legistar.com/" + href.lstrip("/")
            if full not in urls:
                urls.append(full)
        return urls

    # ------------------------------------------------------------------ dating

    def document_date(self, raw: bytes, row_date: date | None = None) -> date | None:
        """The date printed on the agenda, which should agree with the calendar."""
        from local_news.pipeline.dates import head_text

        head = head_text(raw)
        if not head:
            return None
        for match in _DATE.finditer(head[:1500]):
            month = _month(match.group(1))
            if not month:
                continue
            try:
                stated = date(int(match.group(3)), month, int(match.group(2)))
            except ValueError:
                continue
            if row_date is not None and abs((row_date - stated).days) > 45:
                log.info("mesa: agenda states %s, calendar says %s", stated, row_date)
            return stated
        return None


def _page_count(raw: bytes) -> int:
    if raw[:5] != b"%PDF-":
        return 0
    try:
        import pymupdf

        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            return doc.page_count
    except Exception:
        return 0


def _merge(parts: list[bytes]) -> bytes:
    """One byte-stable PDF: the agenda first, then each linked document.

    Ingest hashes these bytes, so the output must not vary between runs: the Info
    dates and the file id are pinned.
    """
    import pymupdf

    out = pymupdf.open()
    try:
        for raw in parts:
            with pymupdf.open(stream=raw, filetype="pdf") as src:
                out.insert_pdf(src)
        out.set_metadata({
            "creationDate": "D:20000101000000Z",
            "modDate": "D:20000101000000Z",
            "producer": "mesa-legistar",
            "creator": "mesa-legistar",
        })
        return out.tobytes(garbage=3, deflate=True, no_new_id=True)
    finally:
        out.close()


def _month(name: str) -> int | None:

    lower = name.lower()
    for index, month in enumerate(_MONTHS, start=1):
        if month.startswith(lower[:3]):
            return index
    return None
