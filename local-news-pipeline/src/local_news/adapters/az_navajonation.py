# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Navajo Nation (Office of Legislative Services DIBB) adapter.

Source: https://dibb.nnols.org/publicreporting.aspx

The public reporting table lists every piece of Navajo Nation Council
legislation with its activity date, legislation number, title, sponsor and
status. The table is server rendered in full (the pager on the page is
client-side DataTables), so one GET carries the whole record and the adapter
filters by date locally.

Each result opens a PublicViewBill page holding the bill text plus the
committee reports and OLC review documents that have been filed against it.
The LLM reads the whole set, so ``fetch()`` merges every document on that page
into one PDF in page order. The stored source link stays the PublicViewBill
page, which is the address a reader can open and follow each document from.

``/api/FileInfo/GetUri/?serviceRequestFileId=<guid>`` serves the PDF bytes
directly and needs nothing but a browser user agent.
"""
from __future__ import annotations

import html
import logging
import re
import time
from datetime import date, datetime

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

LIST_URL = "https://dibb.nnols.org/publicreporting.aspx"
BILL_URL = "https://dibb.nnols.org/PublicViewBill.aspx?serviceID="
FILE_URL = "https://dibb.nnols.org/api/FileInfo/GetUri/?serviceRequestFileId="

_ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.S | re.I)
_CELL_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S | re.I)
_DATE_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
_SERVICE_RE = re.compile(r"serviceID=([0-9a-fA-F-]{36})")
_FILE_RE = re.compile(r"serviceRequestFileId=([0-9a-fA-F-]{36})")

# A bill carries the text plus one report per committee that touched it; a
# handful is normal, a runaway page is capped so one bill cannot cost forever.
MAX_DOCUMENTS = 8


def _text(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment or "")).strip()


class AzNavajoNationAdapter(Adapter):
    platform = "navajo-nation"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._list_url = (self.source_url or LIST_URL).rstrip("/")

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str, timeout: int = 60) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=timeout,
                         follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self._list_url, timeout=120).text
        docs: list[Document] = []
        seen: set[str] = set()
        for meeting_date, number, res_number, title, status, service_id in self._parse_list(page):
            if meeting_date < since.date():
                continue
            if service_id in seen:
                continue
            seen.add(service_id)
            label = f"Navajo Nation legislation {number}"
            if res_number:
                label += f" ({res_number})"
            docs.append(
                Document(
                    source_url=BILL_URL + service_id,
                    doc_type="agenda",
                    body_name="Navajo Nation Council",
                    meeting_date=meeting_date,
                    title=(f"{label}: {title}" if title else label)[:500],
                )
            )
        log.info("navajo-nation: %d legislation rows on or after %s", len(docs), since.date())
        return docs

    @staticmethod
    def _parse_list(page: str) -> list[tuple[date, str, str, str, str, str]]:
        out: list[tuple[date, str, str, str, str, str]] = []
        for row in _ROW_RE.findall(page):
            service = _SERVICE_RE.search(row)
            if not service:
                continue
            cells = [_text(c) for c in _CELL_RE.findall(row)]
            if len(cells) < 7:
                continue
            found = _DATE_RE.search(cells[0])
            if not found:
                continue
            month, day, year = (int(g) for g in found.groups())
            try:
                meeting_date = date(year, month, day)
            except ValueError:
                continue
            number = cells[1]
            res_number = cells[2]
            title = " ".join(cells[3].split())
            status = cells[6]
            if not number or not title:
                continue
            out.append((meeting_date, number, res_number, title, status, service.group(1)))
        return out

    def _documents(self, page: str) -> list[str]:
        """Unique file ids on a bill page, in the order the page lists them."""
        ids: list[str] = []
        for file_id in _FILE_RE.findall(page):
            if file_id not in ids:
                ids.append(file_id)
        return ids[:MAX_DOCUMENTS]

    def fetch(self, document: Document) -> bytes:
        page = self._get(document.source_url).text
        file_ids = self._documents(page)
        if not file_ids:
            # A brand new bill can sit on the list before its text is uploaded.
            raise RuntimeError(f"no documents on {document.source_url}")
        parts: list[bytes] = []
        for index, file_id in enumerate(file_ids):
            if index:
                time.sleep(1.0 / max(settings.requests_per_second, 0.01))
            try:
                raw = self._get(FILE_URL + file_id, timeout=180).content
            except httpx.HTTPError as exc:
                # A bill's document table keeps rows for files that have since
                # been replaced; the dead ones 404. One miss never loses the bill.
                log.warning("navajo-nation: %s unavailable (%s)", file_id, exc)
                continue
            if raw[:5] == b"%PDF-":
                parts.append(raw)
            else:
                log.info("navajo-nation: %s is not a PDF, skipped", file_id)
        if not parts:
            raise RuntimeError(f"no readable documents on {document.source_url}")
        if len(parts) == 1:
            return parts[0]
        return self._merge(parts)

    @staticmethod
    def _merge(parts: list[bytes]) -> bytes:
        """Concatenate the bill and its reports in page order into one PDF.

        The output must be byte-stable: ingest hashes the fetched bytes, so a merge
        that stamps a fresh creation time stores every bill again on every run.
        Pinning the Info dates and dropping the regenerated /ID fixes that.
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
                "producer": "navajo-nation",
                "creator": "navajo-nation",
            })
            return out.tobytes(garbage=3, deflate=True, no_new_id=True)
        except Exception as exc:  # a broken member must not lose the bill text
            log.warning("navajo-nation: merge failed (%s), keeping the bill text", exc)
            return parts[0]
        finally:
            out.close()

    def meeting_date_from_title(self, title: str) -> date | None:
        found = _DATE_RE.search(title or "")
        if not found:
            return None
        month, day, year = (int(g) for g in found.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None

    # The Legislative Summary Sheet opens every bill: "DATE: November 17, 2026".
    # The portal's activity column is the upload stamp, which can follow by days.
    _SUMMARY_DATE = re.compile(
        r"\bDATE:\s*([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(20\d{2})", re.I)
    _SUMMARY_DATE_NUM = re.compile(r"\bDATE:\s*(\d{1,2})/(\d{1,2})/(20\d{2})")
    _MONTHS = ("january", "february", "march", "april", "may", "june", "july",
               "august", "september", "october", "november", "december")

    def document_date(self, raw: bytes, row_date: date | None = None) -> date | None:
        from local_news.pipeline.dates import head_text

        head = head_text(raw)
        if not head:
            return None
        stated: date | None = None
        found = self._SUMMARY_DATE.search(head)
        if found:
            name = found.group(1).lower()
            month = next((i + 1 for i, m in enumerate(self._MONTHS)
                          if m.startswith(name[:3])), None)
            if month:
                try:
                    stated = date(int(found.group(3)), month, int(found.group(2)))
                except ValueError:
                    stated = None
        if stated is None:
            numeric = self._SUMMARY_DATE_NUM.search(head)
            if numeric:
                try:
                    stated = date(int(numeric.group(3)), int(numeric.group(1)),
                                  int(numeric.group(2)))
                except ValueError:
                    stated = None
        if stated is None:
            return None
        if row_date is not None:
            # A summary sheet dated 120 days before the row is a re-post of an old
            # bill, not this record's date; a date after the row means a template typo.
            delta = (row_date - stated).days
            if delta < -7 or delta > 120:
                log.info("navajo-nation: document date %s does not fit the row date %s, "
                         "keeping the row date", stated, row_date)
                return None
        return stated
