# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Somerton, AZ — CivicWeb (iCompass) meeting portal.

Source: https://cityofsomerton.civicweb.net/Portal/MeetingTypeList.aspx

The portal lists meetings as ``MeetingInformation.aspx?Id=N`` with a label
carrying the type and date, e.g. ``City Council - 20 Oct 2026``. City Council
(type 10) and Special Council Meeting (type 22) rows are council business;
Work Session (type 16) rows are dropped. Each meeting page embeds its agenda
document as ``/document/<id>/<title>.pdf?handle=…`` and that URL serves the
PDF bytes directly.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime

from curl_cffi import requests as rs

from local_news.adapters.base import Adapter
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)

_HOST = "https://cityofsomerton.civicweb.net"
_LIST = f"{_HOST}/Portal/MeetingTypeList.aspx"
_MEETING = re.compile(
    r'href="/Portal/MeetingInformation\.aspx\?Id=(\d+)"[^>]*>\s*'
    r'((?:City Council|Special Council Meeting)\s*-\s*\d{1,2}\s+[A-Z][a-z]{2}\s+\d{4})',
    re.I)
_DOC = re.compile(r'href="(/document/\d+/[^"]+?\.pdf\?handle=[^"]+)"', re.I)
_DATE = re.compile(r"(\d{1,2})\s+([A-Z][a-z]{2})\s+(\d{4})")
_MONTHS = {m: i for i, m in enumerate(
    ("jan feb mar apr may jun jul aug sep oct nov dec").split(), 1)}


class AzSomertonAdapter(Adapter):
    platform = "somerton"

    def _get(self, url: str, timeout: int = 120) -> rs.Response:
        resp = rs.get(url, impersonate="chrome", timeout=timeout, verify=False,
                      allow_redirects=True)
        resp.raise_for_status()
        return resp

    def list_new_documents(self, since: datetime) -> list[Document]:
        page = self._get(_LIST).text
        docs: list[Document] = []
        for meeting_id, label in _MEETING.findall(page):
            meeting_date = self._date(label)
            if meeting_date is None or meeting_date < since.date():
                continue
            try:
                info = self._get(f"{_HOST}/Portal/MeetingInformation.aspx?Id={meeting_id}")
            except Exception as exc:
                log.warning("%s: meeting %s failed: %s", self.platform, meeting_id, exc)
                continue
            found = _DOC.search(info.text)
            if not found:
                continue
            docs.append(Document(
                source_url=_HOST + found.group(1).replace("&amp;", "&"),
                doc_type="agenda",
                body_name="City Council",
                meeting_date=meeting_date,
                title=label.strip(),
            ))
        docs.sort(key=lambda d: d.meeting_date, reverse=True)
        return docs

    @staticmethod
    def _date(label: str):
        match = _DATE.search(label)
        if not match:
            return None
        month = _MONTHS.get(match.group(2).lower()[:3])
        if not month:
            return None
        try:
            return date(int(match.group(3)), month, int(match.group(1)))
        except ValueError:
            return None

    def fetch(self, document: Document) -> bytes:
        return self._get(document.source_url, timeout=240).content
