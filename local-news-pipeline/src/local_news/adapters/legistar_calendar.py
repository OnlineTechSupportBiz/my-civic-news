# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Shared Legistar calendar adapter.

The Legistar Web API's /Matters endpoint returns individual agenda items (staff
memos, ordinances, proclamations), which is not what a reader wants: those are
single line-items with no meeting context, and on some clients the report URLs
belong to a different city entirely. The public Calendar.aspx page is the right
source. Each row is one meeting: body name, date, time, room, and links to the
agenda, the accessible agenda, the minutes and the video.

Scraping the calendar with Scrapling gives one document per meeting, dated by
the meeting's own date, with the agenda (or the minutes of a past meeting) as
the source document. That is what the pipeline drafts from.

Subclasses set `platform` and may narrow `council_tokens` / `skip_tokens`.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, timedelta

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_ROW_DATE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")


class LegistarCalendarAdapter(Adapter):
    platform = "legistar-calendar"
    # a meeting row is used when its body name contains one of these
    council_tokens: tuple[str, ...] = ("city council",)
    # ... and none of these
    skip_tokens: tuple[str, ...] = ("executive session", "canceled", "cancelled")
    calendar_path = "/Calendar.aspx"
    # Legistar client name when it differs from the city slug (apache-junction
    # is served as apachejunction.legistar.com)
    client: str = ""

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        slug = self.client or self.source_url.rstrip("/").split("/")[-1] or "legistar"
        self._client = slug
        self._calendar_url = f"https://{slug}.legistar.com{self.calendar_path}"

    def _headers(self) -> dict:
        return {
            "User-Agent": settings.user_agent,
            "Accept": "text/html,application/xhtml+xml",
        }

    # ---- scraping -----------------------------------------------------
    def _rows(self) -> list[tuple[str, date, dict[str, str]]]:
        """(body name, meeting date, links keyed by link label) for every calendar row."""
        html = self._calendar_html()
        from scrapling import Selector

        page = Selector(html)
        out: list[tuple[str, date, dict[str, str]]] = []
        for tr in page.css("table.rgMasterTable tr"):
            cells = [" ".join(td.css("::text").getall()).strip() for td in tr.css("td")]
            if len(cells) < 2:
                continue
            name = cells[0].replace("\xa0", " ").strip()
            m = _ROW_DATE.search(cells[1])
            if not name or not m:
                continue
            try:
                meeting_date = date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
            except ValueError:
                continue
            links: dict[str, str] = {}
            for a in tr.css("a"):
                href = (a.attrib.get("href") or "").strip()
                if not href.startswith("View.ashx"):
                    continue
                label = " ".join(a.css("::text").getall()).strip().lower()
                if not label:  # the icon link, ignore
                    continue
                links[label] = "https://" + self._client + ".legistar.com/" + href
            out.append((name, meeting_date, links))
        log.info("%s: %d calendar rows, %d council rows", self._client, len(out),
                 sum(1 for n, _, _ in out if self._wanted(n)))
        return out

    def _calendar_html(self) -> str:
        """Scrapling first, plain HTTP second, so cron never depends on one library."""
        try:
            from scrapling.fetchers import Fetcher

            page = Fetcher.get(self._calendar_url, timeout=60)
            return page.html_content
        except Exception as exc:  # noqa: BLE001 - fall back to raw fetch
            log.warning("%s: scrapling failed (%s), using httpx", self._client, exc)
        resp = httpx.get(self._calendar_url, headers=self._headers(), timeout=60, follow_redirects=True)
        resp.raise_for_status()
        return resp.text

    # ---- selection ----------------------------------------------------
    def _wanted(self, name: str) -> bool:
        lower = name.lower()
        return any(t in lower for t in self.council_tokens) and not any(
            t in lower for t in self.skip_tokens
        )

    @staticmethod
    def _pick(links: dict[str, str], meeting_date: date) -> tuple[str, str] | None:
        """Minutes for a meeting that has happened, agenda for anything else."""
        agenda = links.get("agenda") or links.get("accessible agenda")
        minutes = links.get("minutes")
        if minutes and meeting_date < date.today():
            return minutes, "minutes"
        if agenda:
            return agenda, "agenda"
        if minutes:
            return minutes, "minutes"
        return None

    def list_new_documents(self, since: datetime) -> list[Document]:
        cutoff = since.date() if hasattr(since, "date") else since
        docs: list[Document] = []
        seen: set[tuple[str, date]] = set()
        for name, meeting_date, links in self._rows():
            if meeting_date < cutoff or not self._wanted(name):
                continue
            key = (name, meeting_date)
            if key in seen:
                continue
            picked = self._pick(links, meeting_date)
            if picked is None:
                continue
            url, doc_type = picked
            seen.add(key)
            docs.append(
                Document(
                    source_url=url,
                    doc_type=doc_type,
                    body_name=name,
                    meeting_date=meeting_date,
                    title=f"{name} {'minutes' if doc_type == 'minutes' else 'agenda'}"
                    f" ({meeting_date.isoformat()})",
                )
            )
        docs.sort(key=lambda d: d.meeting_date, reverse=True)
        log.info("%s: %d meeting documents in window", self._client, len(docs))
        return docs

    def fetch(self, document: Document) -> bytes:
        resp = httpx.get(
            document.source_url,
            headers={
                "User-Agent": settings.user_agent,
                "Accept": "application/pdf,text/html;q=0.9,*/*;q=0.8",
            },
            timeout=120,
            follow_redirects=True,
        )
        resp.raise_for_status()
        return resp.content
