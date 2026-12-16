# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Meeting-date sanity: recover the year from the document itself.

Several city platforms print the meeting date without a year ("Dec 15") or only imply it
from the page the document sits on, so an adapter has to guess. The guess is wrong whenever
a portal keeps a page up past New Year: a December packet from 2025 served on a page that
still says "Dec 15" is read as the coming December, and the article is published a year
ahead.

The document almost always says the year somewhere in its own text ("Monday, December 15,
2025", "12/15/2025"). This reads the head of the document and, when it finds the adapter's
month and day carrying an explicit year, returns that year. Nothing else in the document is
trusted, so minutes approvals and future-deadline dates cannot move a meeting date.
"""
from __future__ import annotations

import logging
import re
from datetime import date

log = logging.getLogger(__name__)

HEAD_PAGES = 3
HEAD_CHARS = 40_000
MONTHS = [
    ("January", "Jan"), ("February", "Feb"), ("March", "Mar"), ("April", "Apr"),
    ("May", "May"), ("June", "Jun"), ("July", "Jul"), ("August", "Aug"),
    ("September", "Sep", "Sept"), ("October", "Oct"), ("November", "Nov"),
    ("December", "Dec"),
]


def head_text(raw: bytes) -> str:
    """Text of the first pages of a PDF, or the head of an HTML/text document."""
    if raw[:5] == b"%PDF-":
        try:
            import pymupdf

            with pymupdf.open(stream=raw, filetype="pdf") as doc:
                pages = min(HEAD_PAGES, doc.page_count)
                return "\n".join(doc[i].get_text() for i in range(pages))
        except Exception as exc:  # a scanned or broken packet simply yields no text
            log.debug("date check: pdf text failed: %s", exc)
            return ""
    text = raw[:HEAD_CHARS].decode("utf-8", "ignore")
    if "<" in text[:200]:
        text = re.sub(r"(?s)<(script|style).*?</\1>", " ", text)
        text = re.sub(r"<[^>]+>", " ", text)
    return text


YEAR = r"(20\d\d|\d\d)(?!\d)"


def _year(value: str) -> int:
    return int(value) + 2000 if len(value) == 2 else int(value)


def _pattern_years(text: str, month: int, day: int) -> list[int]:
    """Every explicit year written next to this month and day, in any common order."""
    names = [n for n in MONTHS[month - 1]]
    alt = "|".join(re.escape(n) for n in names)
    found: list[int] = []
    # December 15, 2025 / Dec. 15th 2025 / Dec 15 25
    for m in re.finditer(
        rf"\b(?:{alt})\.?\s+0?{day}(?:st|nd|rd|th)?\b(?!\d)[,\s]{{1,3}}{YEAR}",
        text,
        re.IGNORECASE,
    ):
        found.append(_year(m.group(1)))
    # 15 December 2025
    for m in re.finditer(
        rf"\b0?{day}(?:st|nd|rd|th)?\s+(?:{alt})\.?[,\s]{{1,3}}{YEAR}",
        text,
        re.IGNORECASE,
    ):
        found.append(_year(m.group(1)))
    # 20th day of October 2026 (legal/agenda wording)
    for m in re.finditer(
        rf"\b0?{day}(?:st|nd|rd|th)?\s+day\s+of\s+(?:{alt})\.?[,\s]{{1,3}}{YEAR}",
        text,
        re.IGNORECASE,
    ):
        found.append(_year(m.group(1)))
    # 12/15/2025, 12-15-25
    for m in re.finditer(rf"\b0?{month}[/-]0?{day}[/-]{YEAR}", text):
        found.append(_year(m.group(1)))
    # 2025-12-15
    for m in re.finditer(rf"\b(20\d\d)-0?{month}-0?{day}\b", text):
        found.append(int(m.group(1)))
    return found


def correct_meeting_date(meeting_date: date, raw: bytes) -> date:
    """Same month and day, year taken from the document when it states one."""
    text = head_text(raw)
    if not text:
        return meeting_date
    years = [y for y in _pattern_years(text, meeting_date.month, meeting_date.day)
             if abs(y - meeting_date.year) <= 2]
    if not years:
        return meeting_date
    # Most common year in the head wins; ties keep the earliest, which is the meeting's own
    # notice rather than a later deadline.
    year = sorted(set(years), key=lambda y: (-years.count(y), y))[0]
    if year == meeting_date.year:
        return meeting_date
    try:
        return meeting_date.replace(year=year)
    except ValueError:  # Feb 29 outside a leap year, keep the adapter's answer
        return meeting_date
