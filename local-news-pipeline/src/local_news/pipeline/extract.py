# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Extract: PDF/HTML to text, then LLM to facts JSON (Redis only).

Temp file and extracted text are deleted after facts are stored.
Ceremonial-only sources are marked processed with no article.
"""
from __future__ import annotations

import logging
from datetime import datetime

import httpx

from local_news.config import settings
from local_news.pipeline.context import Ctx, log_run
from local_news.pipeline.ingest import Ingested
from local_news.pipeline.schemas import Facts

log = logging.getLogger(__name__)

EXTRACT_SYSTEM = """You extract newsworthy facts from Arizona city council public records.

Record every subject the council takes up publicly: items that are presented,
discussed, considered, scheduled or directed to staff count exactly as much as
items that are voted on. Subjects worth capturing include spending and budgets,
contracts, taxes and fees, zoning and land use, ordinances, public hearings,
appointments, capital projects, service changes, and policy direction to staff.
For each subject, write a short factual record of what the document says, and
carry the numbers, dollar amounts, dates, addresses and names the document
states. Condense: one short sentence per point, the plainest words that keep
the meaning, written so an 8th grader follows it. Convert a long legalese item
into what it actually does to the town, and keep the figures exact.

Return ONLY JSON with this shape:
{"items":[{"title":"...","summary":"<=300 chars","page":4,"quote":"<=200 chars",
"amounts":["$4,200,000"],"addresses":["..."]}],
"votes":[{"motion":"...","result":"passed","tally":"5-2","page":7}]}

Use page numbers from the document when visible, else null. Keep summaries and
quotes within their limits. A document that carries only ceremony (invocations,
proclamations, approval of prior minutes, sign toppers) has no items.
"""

FACTS_SCHEMA_HINT = (
    'Respond with ONLY: {"items":[{"title":str,"summary":str,"page":int|null,'
    '"quote":str,"amounts":[str],"addresses":[str]}],'
    '"votes":[{"motion":str,"result":str,"tally":str,"page":int|null}]}'
)


OCR_MAX_PAGES = 250
OCR_MIN_CHARS = 200
OCR_STOP_CHARS = 80000


def _garbled(text: str) -> bool:
    """True when a text layer is junk, not just short.

    Some municipal PDFs embed font subsets with no ToUnicode map, so extraction
    yields control codes and private-use glyphs. The character count looks
    healthy, so the OCR fallback never fired and the junk went to extract.
    """
    sample = text[:4000]
    if not sample:
        return True
    odd = sum(
        1
        for ch in sample
        if (ord(ch) < 32 and ch not in "\n\r\t") or 0xE000 <= ord(ch) <= 0xF8FF
    )
    readable = sum(1 for ch in sample if ch.isalnum() or ch.isspace() or ch in ".,;:'\"()$/%-")
    return odd / len(sample) > 0.02 or readable / len(sample) < 0.75


def _pdf_text(path) -> str:
    import fitz  # PyMuPDF

    doc = fitz.open(path)
    pages = []
    for i, page in enumerate(doc):
        text = page.get_text().strip()
        if text:
            pages.append(f"[page {i + 1}]\n{text}")
    joined = "\n\n".join(pages)
    if (len(joined) < OCR_MIN_CHARS or _garbled(joined)) and doc.page_count <= OCR_MAX_PAGES:
        # Scanned agenda (image pages, no text layer): OCR it rather than
        # dropping the meeting. The page cap used to be 90, which silently
        # skipped Winslow's 101-page packets and left extract with nothing.
        # OCR stops early once it has enough text to draft from.
        try:
            joined = _ocr_pdf(doc) or joined
        except Exception as exc:  # OCR is best-effort
            log.warning("ocr failed for %s: %s", path, exc)
    doc.close()
    return joined


def _ocr_pdf(doc) -> str:
    from rapidocr_onnxruntime import RapidOCR

    ocr = RapidOCR()
    pages = []
    total = 0
    for i, page in enumerate(doc):
        res, _ = ocr(page.get_pixmap(dpi=200).tobytes("png"))
        text = " ".join(r[1] for r in (res or [])).strip()
        if text:
            pages.append(f"[page {i + 1}]\n{text}")
            total += len(text)
            if total >= OCR_STOP_CHARS:
                log.info("ocr: stopped after %d page(s), %d chars", i + 1, total)
                break
    if pages:
        log.info("ocr: %d page(s) recovered", len(pages))
    return "\n\n".join(pages)


def _hardened(data: dict) -> dict:
    """Truncate/coerce LLM fields to the schema instead of rejecting the whole doc.

    Models routinely emit explicit null (or a bare int for a tally) and pydantic
    then rejects the entire document on a single field.
    """
    for item in data.get("items", []) or []:
        item["title"] = str(item.get("title") or "")[:200]
        item["summary"] = str(item.get("summary") or "")[:300]
        item["quote"] = str(item.get("quote") or "")[:200]
        page = item.get("page")
        item["page"] = page if isinstance(page, int) else None
        item["amounts"] = [str(a) for a in (item.get("amounts") or [])]
        item["addresses"] = [str(a) for a in (item.get("addresses") or [])]
    for vote in data.get("votes", []) or []:
        vote["motion"] = str(vote.get("motion") or "")[:200]
        vote["result"] = str(vote.get("result") or "").strip().lower()[:20]
        vote["tally"] = str(vote.get("tally") or "")[:20].strip()
        page = vote.get("page")
        vote["page"] = page if isinstance(page, int) else None
    return data


def _docx_text(path) -> str:
    """python-docx: paragraphs + table cells."""
    import docx

    d = docx.Document(path)
    parts: list[str] = []
    for p in d.paragraphs:
        if p.text.strip():
            parts.append(p.text)
    for t in d.tables:
        for row in t.rows:
            row_txt = " | ".join(c.text for c in row.cells if c.text.strip())
            if row_txt:
                parts.append(row_txt)
    return "\n".join(parts)


def _pptx_text(path) -> str:
    """python-pptx: all slide shapes text."""
    from pptx import Presentation

    prs = Presentation(path)
    parts: list[str] = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text.strip():
                parts.append(shape.text)
            if shape.has_table:
                for row in shape.table.rows:
                    cells = [c.text for c in row.cells if c.text.strip()]
                    if cells:
                        parts.append(" | ".join(cells))
    return "\n".join(parts)


def _legacy_doc_text(data: bytes) -> str:
    """Legacy .doc (OLE compound file): strip OLE binary, keep printable text run.

    Without antiword this is best-effort: extract printable ASCII runs longer
    than 4 chars and join them, skipping control bytes.
    """
    import re

    text = data.decode("utf-8", errors="ignore")
    runs = re.findall(r"[\x20-\x7e]{4,}", text)
    return " ".join(runs)


def _text_for(in_: Ingested) -> str:
    data = in_.temp_path.read_bytes()
    if data[:5] == b"%PDF-":
        return _pdf_text(in_.temp_path)
    if data[:2] == b"PK":
        # ZIP-based OOXML: .docx or .pptx
        import zipfile

        names = zipfile.ZipFile(in_.temp_path).namelist()
        if any(n.startswith("word/") for n in names):
            return _docx_text(str(in_.temp_path))
        if any(n.startswith("ppt/") for n in names):
            return _pptx_text(str(in_.temp_path))
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return _legacy_doc_text(data)
    return data.decode("utf-8", errors="ignore")


def _page_count(in_: Ingested) -> int:
    data = in_.temp_path.read_bytes()[:5]
    if data == b"%PDF-":
        import pymupdf

        with pymupdf.open(in_.temp_path) as doc:
            return doc.page_count
    return 0


def extract(ctx: Ctx, in_: Ingested) -> Facts | None:
    started = datetime.now()
    pages = _page_count(in_)
    in_.pages = pages  # type: ignore[attr-defined]
    # A retry re-runs the whole document, including a 27 MB download and the
    # PyMuPDF text pass. Cache the text against the source hash.
    text = ctx.facts.get_text(in_.source_hash)
    if not text:
        # An empty cached value (a scan read before OCR existed) must not
        # short-circuit the document; only cache real text.
        text = _text_for(in_)
        if text:
            ctx.facts.put_text(in_.source_hash, text)
    # Page count alone is a poor guard: a scanned 250-page packet can hold 5k
    # characters while a 40-page text agenda holds 400k. The LLM cost follows
    # the text, so gate on characters and keep the page cap as a fallback for
    # documents with no extractable text at all (pure scans).
    if not text and getattr(in_.document, "alt_url", None):
        # A pure scan with no text layer and too many pages to OCR: fall back
        # to the meeting's own short agenda, which is scannable.
        try:
            from local_news.adapters.base import get_adapter

            adapter = get_adapter(ctx.city.platform, ctx.city.source_url)
            alt = in_.document.model_copy(
                update={"source_url": in_.document.alt_url, "alt_url": None})
            raw = adapter.fetch(alt)
            old_path = in_.temp_path
            alt_path = old_path.with_name(old_path.stem + "-alt.pdf")
            alt_path.write_bytes(raw)
            in_.temp_path = alt_path  # cleaned up by the caller's finally
            old_path.unlink(missing_ok=True)
            in_.document = alt
            text = _text_for(in_)
            if text:
                ctx.facts.put_text(in_.source_hash, text)
                log.info("extract %s: scan of %d pages, used the agenda file",
                         alt.source_url, pages)
                pages = _page_count(in_)
        except Exception as exc:
            log.warning("extract: agenda fallback failed: %s", exc)
    too_big = len(text) > settings.max_doc_chars or (
        pages > settings.max_doc_pages and len(text) < 1000
    )
    if too_big:
        # Council agendas run ~3-6 pages; the rest of a packet is attachments
        # (invoices, audit schedules, engineering plans) that cost many LLM calls
        # for little story value. Prefer the meeting's own short agenda document
        # when the platform publishes one, and skip only when it does not.
        alt = getattr(in_.document, "alt_url", None)
        if alt and not getattr(in_, "swapped_alt", False):
            try:
                # Granicus hands the agenda out behind a 302 to an HTML
                # attachment, so follow redirects and accept any real document.
                data = httpx.get(alt, timeout=120, follow_redirects=True, verify=False,
                                 headers={"User-Agent": settings.user_agent}).content
                if len(data) > 1024:
                    in_.temp_path.write_bytes(data)  # type: ignore[attr-defined]
                    in_.swapped_alt = True  # type: ignore[attr-defined]
                    in_.document.source_url = alt
                    log.info("extract %s: %d pages over %d, using the agenda file instead",
                             in_.document.source_url, pages, settings.max_doc_pages)
                    return extract(ctx, in_)
            except Exception as exc:
                log.warning("extract %s: agenda fallback failed: %s", alt, exc)
        ctx.facts.mark_processed(in_.source_hash)
        in_.oversize = True  # type: ignore[attr-defined]
        log.info("extract %s: oversize (%d pages, %d chars), skipped",
                 in_.document.source_url, pages, len(text))
        return None
    # keep for truth agent downstream (source of truth for claims)
    in_.raw_text = text  # type: ignore[attr-defined]
    # Chandler packets are megabytes / thousands of pages. Extract in
    # 24k-char chunks and merge the facts, so a 2600-page packet is fully
    # covered instead of truncated at the first chunk.
    size = settings.extract_chunk_chars
    chunks = [text[i:i + size] for i in range(0, len(text), size)] or [""]
    items: list[dict] = []
    votes: list[dict] = []
    tokens_in = tokens_out = 0
    for chunk in chunks:
        r = ctx.llm.complete_json(
            EXTRACT_SYSTEM,
            f"Document: {in_.document.title}\nBody: {in_.document.body_name}\n"
            f"Meeting: {in_.document.meeting_date}\n\n{chunk}\n\n{FACTS_SCHEMA_HINT}",
            # A fact-dense chunk returns a long JSON list; 4k truncates it and
            # the truncated object will not parse.
            max_tokens=settings.llm_output_tokens_extract,
        )
        data = _hardened(r.data)
        items.extend(data.get("items", []) or [])
        votes.extend(data.get("votes", []) or [])
        tokens_in += r.tokens_in or 0
        tokens_out += r.tokens_out or 0
    # merge dedupe by title+page
    seen = set()
    items = [it for it in items if not (it.get("title"), it.get("page")) in seen and not seen.add((it.get("title"), it.get("page")))]
    votes = votes[:64]
    facts = Facts.model_validate({"items": items[:200], "votes": votes})
    if not facts.items and not facts.votes:
        ctx.facts.mark_processed(in_.source_hash)
        if not ctx.dry_run:
            log_run(ctx.city.id, "extract", "ok", started,
                    tokens_in=tokens_in, tokens_out=tokens_out,)
        log.info("extract %s: ceremonial/empty, marked processed", in_.document.source_url)
        return None
    ctx.facts.put(in_.source_hash, facts)
    if not ctx.dry_run:
        log_run(ctx.city.id, "extract", "ok", started,
                tokens_in=tokens_in, tokens_out=tokens_out,)
    log.info("extract %s: %d items, %d votes", in_.document.source_url,
             len(facts.items), len(facts.votes))
    return facts


def cleanup(in_: Ingested) -> None:
    try:
        in_.temp_path.unlink(missing_ok=True)
    except OSError:
        pass
