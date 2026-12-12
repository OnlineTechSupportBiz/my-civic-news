# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Camp Verde, AZ - plain PDF links on the Town Council agendas page.

The town runs a small custom CMS at ``campverde.az.gov``. The council page
``/government/town_council/agendas_minutes.php`` is one long HTML list of every
document the clerk has posted, one anchor each, absolute paths under
``/government/town_council/...``. Filenames carry the meeting date and the kind:

    11-18-2026 Regular Session Meeting Packet Bookmarked.pdf
    10-14-2026 Special Session Meeting Agenda AMENDED.pdf
    Clerks/Town Council/11-04-2026 Regular Session Meeting Agenda AMENDED.pdf

so the date comes from the filename, never from the link text (every link text is
"Copy document link"). Folder layout is inconsistent - some years sit under
``Clerks/``, some under ``Documents/Government/Town Council/Agendas and
Minutes/<year>/Packet/`` - which is why the parse works off the basename only.

The host matters: ``www.campverde.az.gov`` soft-rewrites every PDF request to the
HTML page (200, text/html, 207 KB), while the bare ``campverde.az.gov`` serves the
real file - so ``source_url`` must stay on the bare host and documents resolve
against it.

Older years use an undashed ``MMDDYYYY`` prefix, minutes end in ``Minutes`` and
cancelled meetings carry ``Cancelled`` or ``CANCELED``, so those are dropped. One
meeting can appear several times (amended agenda, bookmarked packet, split
packets PT1..PT5); the adapter keeps one document per date and kind, preferring a
packet, then an amended version, then the newest ``?t=`` cache stamp.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import quote, unquote, urljoin, urlsplit

import httpx
from curl_cffi import requests as cr

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

DATE_DASHED_RE = re.compile(r"(?<!\d)(\d{1,2})-(\d{1,2})-(\d{4})(?!\d)")
DATE_COMPACT_RE = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{4})(?!\d)")
ANCHOR_RE = re.compile(r'<a[^>]+href="([^"]+\.pdf[^"]*)"', re.I)
SKIP_RE = re.compile(r"cancel|executive|minute|retreat", re.I)
# "Sesson" is a real typo in the clerk's filenames ("11-04-2026 Regular Sesson Meeting
# Packet Bookmarked.pdf"), and it cost the full packet on that date.
KIND_RE = re.compile(r"(regular|special)\s+sess\w*", re.I)


class AzCampVerdeAdapter(Adapter):
    platform = "camp-verde"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _page(self) -> str:
        resp = cr.get(self.source_url, impersonate="chrome", headers=self._headers(), timeout=90)
        resp.raise_for_status()
        return resp.text

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._page()
        # Revize publishes documents at the site root, not under the page's own
        # directory: the listing at /government/town_council/ links paths like
        # "Clerks/Town Council/x.pdf" that only resolve from "/".
        root = "https://" + urlsplit(self.source_url).netloc + "/"
        best: dict[tuple[date, str], tuple[tuple, str, str]] = {}
        for href in ANCHOR_RE.findall(page):
            url = urljoin(root, href)
            name = unquote(url.split("?")[0].rsplit("/", 1)[-1])
            if SKIP_RE.search(name):
                continue
            kind_m = KIND_RE.search(name)
            if not kind_m:
                continue
            meeting_date = self._date_from(name)
            if meeting_date is None or meeting_date < since.date():
                continue
            kind = kind_m.group(1).title() + " Session"
            stamp = re.search(r"[?&]t=(\d+)", url)
            rank = (
                1 if "packet" in name.lower() else 0,
                1 if "amend" in name.lower() else 0,
                int(stamp.group(1)) if stamp else 0,
            )
            key = (meeting_date, kind)
            if key not in best or rank > best[key][0]:
                best[key] = (rank, url, name)
        docs: list[Document] = []
        for (meeting_date, kind), (_rank, url, name) in sorted(best.items()):
            docs.append(
                Document(
                    source_url=url,
                    doc_type="agenda",
                    body_name=f"Mayor and Council {kind}",
                    meeting_date=meeting_date,
                    title=f"{kind} {meeting_date.isoformat()}: {name}",
                )
            )
        return docs

    @staticmethod
    def _date_from(name: str) -> date | None:
        for pattern, order in ((DATE_DASHED_RE, "mdy"), (DATE_COMPACT_RE, "mdy")):
            m = pattern.search(name)
            if not m:
                continue
            month, day, year = m.group(1), m.group(2), m.group(3)
            try:
                return date(int(year), int(month), int(day))
            except ValueError:
                continue
        return None

    def fetch(self, document: Document) -> bytes:
        """Plain httpx: curl_cffi's replays get 502 from this origin on PDFs.

        Paths carry literal spaces ("Clerks/Town Council/..."), so they go out
        percent-encoded.
        """
        url = quote(document.source_url, safe=":/?&=%")
        last: Exception | None = None
        for _ in range(3):
            try:
                resp = httpx.get(url, headers=self._headers(), timeout=300, follow_redirects=True)
                resp.raise_for_status()
                return resp.content
            except httpx.HTTPError as exc:
                last = exc
        raise last  # type: ignore[misc]
