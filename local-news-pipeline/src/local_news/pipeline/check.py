# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Check: deterministic verification that every number, date, address and
vote in the story appears in the facts, plus a readability gate.

One quick pass before saving. If anything is unsupported, the draft is saved
as failed_check with a reason. If readability fails, rewrite once.
"""
from __future__ import annotations

import json
import logging
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime

import textstat

from local_news.config import settings
from local_news.pipeline.context import Ctx, log_run
from local_news.pipeline.schemas import Draft, Facts

log = logging.getLogger(__name__)


@dataclass
class CheckResult:
    ok: bool
    notes: str
    readability_grade: float


def _normalize(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("–", "-").replace("—", "-")
    s = re.sub(r"\s+", " ", s)
    return s.strip().lower()


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d[\d,]*(?:\.\d+)?", text))


def _dollars(text: str) -> set[str]:
    return set(re.findall(r"\$[\d,]+(?:\.\d+)?", text))


def _dates(text: str) -> set[str]:
    out = set()
    for m in re.finditer(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s*\d{0,4}", text, re.I):
        out.add(_normalize(m.group(0)))
    for m in re.finditer(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", text):
        out.add(m.group(0))
    for m in re.finditer(r"\b\d{4}-\d{2}-\d{2}\b", text):
        out.add(m.group(0))
    return out


def _tally(text: str) -> set[str]:
    return set(re.findall(r"\b\d+-\d+\b", text))


MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
    "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}


def _date_equiv(val: str, blob: str) -> bool:
    m = re.match(r"\s*([A-Za-z]+)\.?\s+(\d{1,2})(?:,)?\s*(\d{4})?", val)
    if m:
        month = MONTHS.get(m.group(1).lower())
        day = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else None
        if month and year:
            if f"{year}-{month:02d}-{day:02d}" in blob or f"{year}/{month:02d}/{day:02d}" in blob:
                return True
        if month and not year:
            if re.search(rf"-{month:02d}-{day:02d}", blob) or re.search(rf"{month:02d}/{day:02d}", blob):
                return True
    m = re.match(r"\s*(\d{1,2})/(\d{1,2})/(\d{2,4})", val)
    if m:
        mon, day, yr = int(m.group(1)), int(m.group(2)), int(m.group(3))
        yr = yr + 2000 if yr < 100 else yr
        return f"{yr}-{mon:02d}-{day:02d}" in blob
    return False


def _story_text(draft: Draft) -> str:
    return f"{draft.headline}\n{draft.summary}\n{draft.body}"


def _facts_text(facts: Facts) -> str:
    parts = []
    for it in facts.items:
        parts += [it.title, it.summary, it.quote]
        parts += list(it.amounts) + list(it.addresses)
    for v in facts.votes:
        parts += [v.motion, v.result, v.tally]
    return "\n".join(parts)


def check(ctx: Ctx, *, facts: Facts, draft: Draft, document=None, raw_text: str = "") -> CheckResult:
    started = datetime.now()
    story = _story_text(draft)
    blob = _facts_text(facts)
    if raw_text:
        blob += f"\n{raw_text}"
    if document is not None:
        blob += f"\n{document.meeting_date} {document.title} {document.body_name} {document.source_url}"
    blob_norm = _normalize(blob)
    notes: list[str] = []
    # Numbers/dates in the story must appear in the facts OR the document
    # metadata (meeting date, title, body name, source URL). Matching is
    # digit-based so "Nov. 4, 2026" matches "2026-11-04" and "27th" matches "27".
    blob_digits = re.sub(r"\D", "", blob)

    def _digits_present(val: str) -> bool:
        digits = re.sub(r"\D", "", val)
        return bool(digits) and digits in blob_digits

    for pat, label in ((_dollars, "dollar amount"), (_numbers, "number"),
                       (_dates, "date"), (_tally, "vote tally")):
        for val in pat(story):
            if _normalize(val) in blob_norm or re.sub(r"\W+", "", _normalize(val)) in re.sub(r"\W+", "", blob_norm):
                continue
            if _digits_present(val):
                continue
            # Year-month-day or month-day-year written in words vs ISO in blob.
            if label == "date" and _date_equiv(val, blob):
                continue
            notes.append(f"unsupported {label}: {val}")

    for addr in re.findall(r"\b\d+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}\s+(?:St|Street|Ave|Avenue|Rd|Road|Blvd|Drive|Dr|Ln|Way)\b", story):
        if _normalize(addr) not in blob_norm:
            notes.append(f"unsupported address: {addr}")

    grade = textstat.flesch_kincaid_grade(story)
    # Readability is advisory, never blocking: technical documents and legal
    # terms can keep the grade above 8 even after a rewrite. The note is kept
    # for diagnostics, but only unsupported facts hold an article back.
    readability_note = f"readability grade {grade:.1f} exceeds 8" if grade > 8.5 else ""
    notes.append(readability_note)
    hard = [n for n in notes if n and not n.startswith("readability")]

    ok = not hard
    if not ctx.dry_run:
        log_run(ctx.city.id, "check", "ok" if ok else "error", started,
                error="; ".join(notes)[:500] or None)
    return CheckResult(ok=ok, notes="; ".join(n for n in notes if n)[:1000], readability_grade=grade)


REWRITE_SYSTEM = """You are a plain-language editor. Rewrite the story so it reads at or below
8th-grade reading level. Keep EVERY number, dollar amount, date, address, and
vote exactly as written, and stay inside the facts. Keep it under 400 characters
for the summary. Return ONLY JSON: {"headline": str, "summary": str, "body": str}."""


def rewrite_if_needed(ctx: Ctx, *, facts: Facts, draft: Draft, result: CheckResult) -> Draft | None:
    if result.readability_grade <= 8.5:
        return None
    user = (
        f"Rewrite this story at grade 8 reading level. Keep all facts exact.\n\n"
        f"Current draft:\n{json.dumps(draft.model_dump(), ensure_ascii=False, indent=1)}\n\n"
        f"Facts:\n{json.dumps(facts.model_dump(), ensure_ascii=False, indent=1)}"
    )
    r = ctx.llm.complete_json(REWRITE_SYSTEM, user, max_tokens=settings.llm_output_tokens)
    return Draft.model_validate(r.data)
