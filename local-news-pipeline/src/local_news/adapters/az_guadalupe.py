# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Guadalupe (CivicEngage AgendaCenter) adapter.

The town publishes on https://www.guadalupeaz.org/agendacenter, a single-board
CivicEngage centre. Rows carry "Town Council Meeting Material" links with a file
id shaped `_MMDDYYYY-N`, and three anchors per row: `?html=true` (an agenda shell
that fills itself with JavaScript, so it is useless over plain HTTP), the plain
agenda PDF, and often `?packet=true` for the full packet.

Both PDFs are sometimes a one page stub that only lists attachment titles
("07 23 26 Regular Council Meeting Agenda", "07 23 26 Legal Action Summary").
fetch() therefore tries the packet, measures its extracted text, and falls back
to the plain agenda PDF or the shell HTML when the packet is a stub. Real
packets run hundreds of pages, so the richest of the candidates wins.

Rows repeat a date in two ids (an agenda row and a packet row), so the adapter
collects every id per date, prefers the packet anchor, and emits one document per
meeting date.
"""
from __future__ import annotations

import html
import logging
import re
from datetime import date, datetime

import httpx
import pymupdf

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

ROW_RE = re.compile(r'<tr id="row[^"]*" class="catAgendaRow">(?P<body>.*?)</tr>', re.S)
ID_RE = re.compile(r"_(?P<m>\d{2})(?P<d>\d{2})(?P<y>\d{4})-(?P<n>\d+)")


class AzGuadalupeAdapter(Adapter):
    platform = "guadalupe"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        self._base = self.source_url.rstrip("/")

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _get(self, url: str) -> httpx.Response:
        resp = httpx.get(url, headers=self._headers(), timeout=120, follow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(self._base).text
        docs: list[Document] = []
        for meeting_date, label, file_id in self._parse_list(page):
            if meeting_date < since.date():
                continue
            docs.append(
                Document(
                    source_url=f"{self._base}/ViewFile/Agenda/{file_id}?packet=true",
                    doc_type="agenda",
                    body_name=label,
                    meeting_date=meeting_date,
                    title=f"{label} {meeting_date.isoformat()}",
                )
            )
        return docs

    def _parse_list(self, page: str) -> list[tuple[date, str, str]]:
        """(meeting date, label, file id), one entry per date, packet id preferred."""
        best: dict[date, tuple[str, str]] = {}
        for row in ROW_RE.finditer(page):
            body = html.unescape(row.group("body"))
            label_m = next((m for m in re.finditer(r'aria-label="[^"]*?,?\s*([A-Za-z ]+?) Material', body)), None)
            if not label_m:
                continue
            label = label_m.group(1).strip() or "Town Council Meeting"
            if "council" not in label.lower():
                continue
            packet = re.search(r"ViewFile/Agenda/(_\d{8}-\d+)\?packet=true", body)
            plain = ID_RE.search(body)
            chosen = packet.group(1) if packet else (plain.group(0) if plain else None)
            match = ID_RE.search(chosen) if chosen else None
            md = self._date_from(match) if match else None
            if md is None:
                continue
            prior = best.get(md)
            if prior is None or (packet and not prior[1]):
                best[md] = (label, chosen if packet else "")
            if prior is not None and prior[1]:
                best[md] = (label, prior[1])
        # A date can appear as an agenda row and a separate packet row.
        packet_ids = {m.group(1) for m in re.finditer(r"ViewFile/Agenda/(_\d{8}-\d+)\?packet=true", page)}
        out: list[tuple[date, str, str]] = []
        for md, (label, file_id) in sorted(best.items()):
            if not file_id:
                file_id = next((pid for pid in packet_ids if self._date_from(ID_RE.search(pid)) == md), "")
            plain = next((m.group(0) for m in ID_RE.finditer(page) if self._date_from(m) == md), "")
            chosen = file_id or plain
            if chosen:
                out.append((md, label, chosen))
        return out

    @staticmethod
    def _date_from(m: re.Match[str]) -> date | None:
        try:
            return date(int(m.group("y")), int(m.group("m")), int(m.group("d")))
        except ValueError:
            return None

    @staticmethod
    def _text_len(pdf: bytes) -> int:
        if pdf[:5] != b"%PDF-":
            return 0
        try:
            doc = pymupdf.open(stream=pdf, filetype="pdf")
            return sum(len(p.get_text()) for p in doc)
        except Exception:  # noqa: BLE001 - a broken pdf is just an empty one here
            return 0

    def fetch(self, document: Document) -> bytes:
        """The real packet sits on DocumentCenter, linked from the html shell.

        The agenda's own `?packet=true` anchor is usually a one page stub listing
        attachment titles, so the shell at `?html=true` is read for
        DocumentCenter/View links and the packet PDF is fetched from there.
        """
        base = document.source_url.split("?")[0]
        try:
            shell = self._get(base + "?html=true").text
        except httpx.HTTPError as exc:
            log.warning("guadalupe: html shell failed at %s: %s", base, exc)
            shell = ""
        links = re.findall(r'href="(/DocumentCenter/View/\d+[^"]*)"', shell)
        if not links:
            # The shell sometimes comes back without its links (a slow or cut
            # response); one retry is worth more than drafting the stub packet.
            try:
                shell = self._get(base + "?html=true").text
            except httpx.HTTPError:
                pass
            links = re.findall(r'href="(/DocumentCenter/View/\d+[^"]*)"', shell)
        links.sort(key=lambda u: 0 if "acket" in u else 1)
        best: tuple[int, bytes] = (0, b"")
        for link in links:
            try:
                resp = self._get("https://www.guadalupeaz.org" + html.unescape(link))
            except httpx.HTTPError as exc:
                log.warning("guadalupe: %s failed: %s", link, exc)
                continue
            score = self._text_len(resp.content)
            if score > best[0]:
                best = (score, resp.content)
            if score > 2000:
                return resp.content
        if best[0] > 200:
            return best[1]
        # Last resort: the agenda's own anchor, then whatever the shell held.
        for query in ("?packet=true", ""):
            try:
                resp = self._get(base + query)
            except httpx.HTTPError:
                continue
            if self._text_len(resp.content) > best[0]:
                best = (self._text_len(resp.content), resp.content)
        if not best[0]:
            log.warning("guadalupe: nothing usable at %s", document.source_url)
            return shell.encode("utf-8")
        return best[1]
