# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Reviewer/editor agent.

One LLM call per loop that does the job a desk editor does: read the draft
against the original document, fix anything the document does not say, and
return it in clearer words. The article is a news story either way. The job
is that any reader can follow it.

The call reports the fixes it made in ``issues`` and returns the article.
Nothing about it decides whether the article is stored. It always is.

The deterministic check still runs every pass, but only as a measurement:
the reading grade, plus the unsupported-number notes, which go back to the
editor as diagnostics rather than deciding the outcome.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime

from local_news.config import settings
from local_news.pipeline.check import CheckResult, check
from local_news.pipeline.context import Ctx, log_run
from local_news.pipeline.schemas import Draft

log = logging.getLogger(__name__)

EDITOR_SYSTEM = """You are a famous columnist on a local news desk, and the
paper's best writer. You receive a drafted news article, the raw text of the
document it came from, and the facts pulled from that document. Return the
finished piece in your own voice, an opinionated columnist's read on what the
council did, with every fact straight.

Accuracy first. Every number, dollar amount, date, address, name and vote in
the piece is stated by the source document, exactly as the source states it.
Where the draft claims something the document does not say, replace it with
what the document does say, or cut it.

Punctuate with commas, colons and full stops. Where an em dash would normally sit,
use a comma or start a new sentence, so the finished copy carries no em dashes.

Then write it the way the best data journalism is written. The facts are the
spine; the telling is yours:

- Open with the strongest opening you can find, and choose it deliberately: a
  person, a corner of town, a plain consequence, a telling detail. Name the one
  item a neighbour would open on, the border road, the camping rules, and
  open there. Figures are the backup, so lead with them only when a figure
  genuinely is the story. The data supports the opening rather than replacing
  it.
- Humanize the whole piece. Bring in the concrete example, the short case, the
  line someone actually said, close to where it matters. Keep case material
  and quotes running through the piece instead of saving them for the end.
- Let a few facts stay in the background. The figures that carry the "what" and
  "how much" can sit in a sentence the prose explains around.
- Hold the full context back. A paragraph a few graphs in is the place to tell
  the reader why this matters now; a front-loaded summary of everything flattens
  the piece.
- Stay honest and transparent. Say where a figure comes from, name what the
  record does not settle, and put the sourcing detail where it reads naturally,
  usually late or in a closing paragraph.
- A viewpoint is welcome, in the telling: a wry line, a sharp verb, a plain
  verdict on what it means for the town. Facts stay untouched by it.
- Structure serves the story and the reader, so vary it. A hard news item can
  still run straight; a consequential one can build.
- Where the record is a long list of items, order them by consequence and write
  them as sentences, folding the procedural detail in as you go. Bullets are
  for genuinely parallel short facts, so two or three of them at most; a page
  of bullets is minutes, not a column.
- Give the reader your own read somewhere in the middle or at the close. One
  line about what it means for the town, in your voice, is what makes it a
  column. End on that closing line instead of stopping dead on the last agenda
  item, and end on the writing alone. The piece carries no byline and no
  writer's name.

The copy itself stays easy. One idea per sentence, sentences short, ordinary
words ("buy" over "purchase", "get" over "obtain", "about" over
"approximately"), a reading grade at 8 or below, so any neighbour follows the
piece without strain. Keep legal names as they are and explain a term in a few
plain words the first time it appears. Abbreviations the draft uses keep
working. Numbers count as syllables when the grade is measured, so give figures
their own short sentence.

Headline under 20 words, carrying the voice but nothing the record does not
support. Summary is one sentence. Body is prose in Markdown, a blank line
between paragraphs; bullet lists suit short fact lists.

Last, list the problems you had to fix, in a few words each. Empty when the
draft was already accurate and clear. Be concrete.

Return ONLY JSON:
{"issues": [str], "headline": str, "summary": str, "body": str}"""


def _editor(ctx: Ctx, *, facts, document, current: Draft, raw_text: str,
            check_result: CheckResult, issues: list[str]) -> tuple[Draft, dict]:
    facts_json = json.dumps(facts.model_dump(), ensure_ascii=False, indent=1)
    # Keep the prompt inside the model's context window (262,144 tokens for the
    # current model). 200k characters of source is ~50k tokens, leaving plenty
    # of headroom under the reserved output tokens.
    src = (raw_text or "")[:settings.review_max_chars]
    diagnostics = [n for n in (check_result.notes or "").split("; ")
                   if n and not n.startswith("readability")]
    user = (
        f"City: {ctx.city.name}\nBody: {document.body_name}\n"
        f"Meeting: {document.meeting_date}  Title: {document.title}\n\n"
        f"SOURCE TEXT (verbatim extract, the ground truth):\n{src}\n\n"
        f"FACTS (LLM-extracted, may contain errors):\n{facts_json}\n\n"
        f"Current draft:\n{json.dumps(current.model_dump(), ensure_ascii=False, indent=1)}\n\n"
        f"Measured reading grade: {check_result.readability_grade:.1f}\n\n"
        f"Figures the last pass could not find in the source "
        f"(diagnostics, some are false alarms): {'; '.join(diagnostics) or 'none'}\n\n"
        f"Problems to fix from the previous pass: {'; '.join(issues) or 'first pass'}"
    )
    r = ctx.llm.complete_json(EDITOR_SYSTEM, user,
                              max_tokens=settings.llm_output_tokens,
                              effort=settings.llm_reasoning_effort_rewrite)
    data = r.data
    draft = Draft.model_validate(data)
    draft.body = _strip_byline(draft.body)
    issues_out = [str(i)[:160] for i in (data.get("issues") or [])][:20]
    return draft, issues_out


_BYLINE = re.compile(r"\s*(?:\u2014|\u2013|-{1,2})\s*([A-Za-z][\w.-]{1,20})\s*$")


def _strip_byline(body: str) -> str:
    """Drop a trailing writer/model signature such as "— DeepSeek".

    A real sign-off line ("— Reach the City Clerk at (520) 417-7301.") keeps
    its digits and terminator, so only a bare short tail goes.
    """
    tail = body.rstrip()
    m = _BYLINE.search(tail)
    if not m:
        return body
    words = m.group(1)
    if any(ch.isdigit() for ch in words) or len(words.split()) > 2:
        return body
    return tail[: m.start()].rstrip()


def review(
    ctx: Ctx,
    *,
    facts,
    document,
    draft: Draft,
    raw_text: str = "",
) -> tuple[Draft, CheckResult]:
    """One editor pass: the LLM reads the draft against the source, corrects it,
    and returns the article. The measured check still runs, for the reading
    grade and for the unsupported-figure diagnostics in check_notes. The
    article stores whatever the pass produces."""
    started = datetime.now()
    result = check(ctx, facts=facts, draft=draft, document=document, raw_text=raw_text)
    current, issues = _editor(
        ctx, facts=facts, document=document, current=draft,
        raw_text=raw_text, check_result=result, issues=[])
    result = check(ctx, facts=facts, draft=current, document=document, raw_text=raw_text)
    log.info("review(editor) for %s: grade=%.1f issues=%s",
             document.source_url, result.readability_grade, "; ".join(issues)[:160])
    notes = [*issues]
    notes.extend(n for n in (result.notes or "").split("; ") if n)
    final = CheckResult(ok=True, notes="; ".join(dict.fromkeys(notes))[:1000],
                        readability_grade=result.readability_grade)
    if not ctx.dry_run:
        log_run(ctx.city.id, "review", "ok", started, error=f"issues={'; '.join(issues)[:400] or '-'}")
    return current, final
