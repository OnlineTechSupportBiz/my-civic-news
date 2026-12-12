# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Tombstone, AZ — townweb meeting repository (WordPress REST).

Source: https://cityoftombstoneaz.gov/wp-json/wp/v2/twd_repository

The theme's ``twd_repository`` post type holds one record per meeting with
dedicated fields: ``meeting_date`` (ISO), ``agenda`` / ``agenda_pack`` /
``meeting_minutes`` (media attachment ids) and ``additional_doc``. Records are
fetched for the *City Council* (22) and *Special Council Meeting* (43)
categories, the agenda media id is resolved to its file URL, and the pack rides
along as ``alt_url``. Cancelled and rescheduled records are kept — the title
says which — because the change is the news.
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

_BASE = "https://cityoftombstoneaz.gov/wp-json/wp/v2"
_LIST = f"{_BASE}/twd_repository"
_COUNCIL_CATS = "22,43"
_PER_PAGE = 40


class AzTombstoneAdapter(Adapter):
    platform = "tombstone"

    def _get(self, url: str, params: dict | None = None) -> httpx.Response:
        resp = httpx.get(url, params=params,
                         headers={"User-Agent": settings.user_agent,
                                  "Accept": "application/json"},
                         timeout=120, follow_redirects=True)
        resp.raise_for_status()
        return resp

    @staticmethod
    def _media(media_id: object) -> str | None:
        """An id, or the attachment object ``_embed`` puts there instead."""
        if isinstance(media_id, dict):
            guid = media_id.get("guid")
            guid_url = guid.get("rendered") if isinstance(guid, dict) else guid
            return media_id.get("source_url") or guid_url
        if not media_id:
            return None
        try:
            data = httpx.get(f"{_BASE}/media/{int(str(media_id))}",
                             headers={"User-Agent": settings.user_agent,
                                      "Accept": "application/json"},
                             timeout=60, follow_redirects=True)
            data.raise_for_status()
        except (httpx.HTTPError, ValueError):
            return None
        return data.json().get("source_url")

    def list_new_documents(self, since: datetime) -> list[Document]:
        resp = self._get(_LIST, {"twd_repository_cat": _COUNCIL_CATS,
                                 "_embed": 1, "per_page": _PER_PAGE})
        docs: dict[date, Document] = {}
        for row in resp.json():
            stamp = row.get("meeting_date")
            if not stamp:
                continue
            try:
                meeting_date = date.fromisoformat(stamp[:10])
            except ValueError:
                continue
            if meeting_date < since.date() or meeting_date in docs:
                continue
            agenda = self._media(row.get("agenda"))
            if not agenda:
                continue
            title = html.unescape(re.sub(r"<[^>]+>", "", row["title"]["rendered"])).strip()
            docs[meeting_date] = Document(
                source_url=agenda,
                alt_url=self._media(row.get("agenda_pack")),
                doc_type="agenda",
                body_name="City Council",
                meeting_date=meeting_date,
                title=title or f"City Council agenda {meeting_date:%m-%d-%Y}",
            )
        return sorted(docs.values(), key=lambda d: d.meeting_date, reverse=True)

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url).content
