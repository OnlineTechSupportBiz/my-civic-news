# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Superior, AZ — Joomla DOCman agenda folders behind Cloudflare.

Source: https://superioraz.gov/index.php/government/town-council/town-council-meeting-agendas?format=json

Cloudflare blocks curl, curl_cffi and a headless Chromium alike, so the JSON is
read with scrapling's ``StealthyFetcher`` (Camoufox). The page JSON lists the
year folders under ``linked.categories`` — the slugs (``2026-3``) change every
year, so the tree is always walked from this page rather than hard-coded. Each
year folder returns its documents in ``linked.documents`` with a
``links.file.href`` download URL; the title carries ``MM DD YYYY``.
Work sessions are dropped and amended copies outrank the plain agenda.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime

from local_news.adapters._browser import browser_flags
from local_news.adapters.base import Adapter
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_LIST = ("https://superioraz.gov/index.php/government/town-council/"
         "town-council-meeting-agendas?format=json")
_DATE = re.compile(r"^(\d{2}) (\d{2}) (\d{4})")
_SKIP = re.compile(r"work ?session", re.I)


class AzSuperiorAdapter(Adapter):
    platform = "superior"

    def _json(self, url: str) -> dict:
        # imported here so a host without scrapling can still run every other city
        from scrapling.fetchers import StealthyFetcher

        page = StealthyFetcher.fetch(url, headless=True, network_idle=True,
                                     timeout=90000, extra_flags=browser_flags())
        if page.status != 200:
            raise RuntimeError(f"{url} -> {page.status}")
        return page.json()

    def list_new_documents(self, since: datetime) -> list[Document]:
        root = self._json(self.source_url or _LIST)
        docs: dict[date, Document] = {}
        ranks: dict[date, int] = {}
        for category in (root.get("linked") or {}).get("categories", []):
            if not category["title"].isdigit() or int(category["title"]) < since.year:
                continue
            folder_url = category["links"]["self"]["href"]
            offset, total = 0, None
            rows: list[dict] = []
            while total is None or offset < total:
                batch = self._json(f"{folder_url}&offset={offset}")
                rows.extend((batch.get("linked") or {}).get("documents", []))
                total = int(batch["meta"]["total"] or 0)
                offset += int(batch["meta"]["limit"] or 20)
                if not rows:
                    break
            for row in rows:
                title = re.sub(r"\s+", " ", row["title"]).strip()
                if _SKIP.search(title):
                    continue
                match = _DATE.match(title)
                if not match:
                    continue
                try:
                    meeting_date = date(int(match.group(3)), int(match.group(1)),
                                        int(match.group(2)))
                except ValueError:
                    continue
                if meeting_date < since.date():
                    continue
                rank = 1 if re.search(r"amend|correct|revise", title, re.I) else 0
                current = docs.get(meeting_date)
                if current is not None and ranks.get(meeting_date, 0) >= rank:
                    continue
                doc = Document(
                    source_url=row["links"]["file"]["href"],
                    doc_type="agenda",
                    body_name="Town Council",
                    meeting_date=meeting_date,
                    title=title,
                )
                ranks[meeting_date] = rank
                docs[meeting_date] = doc
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    def fetch(self, document: Document) -> bytes:
        """Warm the Cloudflare cookies, then read the PDF with them.

        A PDF URL opened as a page renders Chromium's own viewer wrapper, so the
        bytes come from a second request inside the same browser context.
        """
        from scrapling.fetchers import StealthySession

        with StealthySession(headless=True, extra_flags=browser_flags()) as session:
            session.fetch(document.source_url, network_idle=True)
            resp = session.context.request.get(document.source_url, timeout=120000)
            if resp.status != 200:
                raise RuntimeError(f"{document.source_url} -> {resp.status}")
            return resp.body()
