# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Clifton, AZ - GoDaddy (wsimg/blobby) yearly meeting pages.

`www.cliftonaz.com` is a GoDaddy Website Builder site: plain HTML, no JS needed,
but the markup is a React tree with megabytes of CSS, so parsing is done on the
anchors rather than on any structure.

One page per year: `/2026-meetings`, `/2025-meetings`, and so on. Each meeting
contributes two files, an agenda and a matching public notice:

    <a href="//img1.wsimg.com/blobby/go/<guid>/downloads/<guid>/November%2012%2C
       2026%20Regular%20Meeting%20Agenda.pdf">November 12, 2026 Regular Meeting Agenda
    ...>Public Notice November 12, 2026 Regular Meeting...

The link TEXT carries both the date and the kind, which is why the date is read
from the anchor text and not from the filename. Notices are skipped (the agenda is
the same meeting), and the one agenda per date is kept with Regular outranking
Special.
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

ANCHOR_RE = re.compile(r'(?s)<a[^>]+href="(?P<href>[^"]*blobby[^"]*\.pdf[^"]*)"[^>]*>(?P<text>.*?)</a>')
DATE_RE = re.compile(r"(?P<mon>[A-Z][a-z]+)\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?,?\s+(?P<year>20\d\d)")
LOOSE_DATE_RE = re.compile(r"(?P<mon>[A-Z][a-z]+)\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?\b")


class AzCliftonAdapter(Adapter):
    platform = "clifton"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent}

    def _page(self, url: str) -> str | None:
        resp = httpx.get(url, headers=self._headers(), timeout=60, follow_redirects=True)
        if resp.status_code != 200:
            log.info("clifton: %s -> %s", url, resp.status_code)
            return None
        return resp.text

    def list_new_documents(self, since: datetime) -> list[Document]:
        base = "/".join(self.source_url.split("/")[:3])
        best: dict[date, tuple[int, str, str]] = {}
        for year in range(since.year, datetime.now().year + 1):
            page = self._page(f"{base}/{year}-meetings")
            if not page:
                continue
            anchors = [
                (
                    re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", a.group("text"))).strip(),
                    a.group("href"),
                )
                for a in ANCHOR_RE.finditer(page)
            ]
            for index, (label, href_raw) in enumerate(anchors):
                low = label.lower()
                if "agenda" not in low or "notice" in low:
                    continue
                date_m = DATE_RE.search(label)
                if not date_m:
                    # Some rows omit the year ("September 10th Regular Meeting
                    # Agenda"); the paired Public Notice row beside it carries it.
                    loose = LOOSE_DATE_RE.search(label)
                    if not loose:
                        continue
                    for _near_label, _href in anchors[max(0, index - 2) : index + 3]:
                        full = DATE_RE.search(_near_label)
                        if not full:
                            continue
                        if (
                            full.group("mon") == loose.group("mon")
                            and full.group("day") == loose.group("day")
                        ):
                            date_m = full
                            break
                    if not date_m:
                        continue
                try:
                    meeting_date = datetime.strptime(
                        f"{date_m.group('mon')} {date_m.group('day')} {date_m.group('year')}",
                        "%B %d %Y",
                    ).date()
                except ValueError:
                    continue
                if meeting_date < since.date() or meeting_date > datetime.now().date():
                    continue
                label = re.split(r"\(pdf", label, flags=re.I)[0].strip() or label
                low = label.lower()
                if "committee" in low and "council" not in low:
                    continue  # Roads and Streets Committee, not the council
                rank = 1 if "special" in low else 2
                current = best.get(meeting_date)
                if current and current[0] >= rank:
                    continue
                href = html.unescape(href_raw)
                url = href if href.startswith("http") else "https:" + href
                best[meeting_date] = (rank, url, label)
        return [
            Document(
                source_url=url,
                doc_type="agenda",
                body_name="City Council",
                meeting_date=meeting_date,
                title=label,
            )
            for meeting_date, (_rank, url, label) in sorted(best.items())
        ]

    def fetch(self, document: Document) -> bytes:
        resp = httpx.get(
            document.source_url,
            headers=self._headers(),
            timeout=240,
            follow_redirects=True,
        )
        resp.raise_for_status()
        return resp.content
