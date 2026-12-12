# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Draft: LLM writes a plain-language story (8th-grade reading) from Redis facts.

Uses /config/style_guide.md + city style_notes. Types: preview (agenda),
recap (minutes).
"""
from __future__ import annotations

import json
import logging
from datetime import datetime

from local_news.config import settings
from local_news.pipeline.context import Ctx, log_run
from local_news.pipeline.schemas import Draft, Facts
from local_news.style import load_style_guide

log = logging.getLogger(__name__)

DRAFT_SYSTEM = """You write short plain-language local news stories for a human editor.
Build the story from the facts provided, staying inside the facts.

Rules:
- Write like a journalist, and let the structure serve the story. Open with
  the strongest thing you have, which is often a person, a place or a plain
  consequence rather than a figure. Space the detail into connected, grounded
  paragraphs a reader can follow step by step.
- Write so an 8th grader can understand it (target grade 8 or lower). Mix short
  punches with one longer sentence. Plain words: "spend" not "expend".
- Punctuate with commas, colons and full stops. Where an em dash would normally sit,
  use a comma or start a new sentence, so the copy carries no em dashes.
- Explain any government term or acronym the first time it appears, in plain
  words in the same sentence, e.g. "a zoning change, which decides how land can be used".
- Attribute every claim: "according to the agenda", "the minutes show", "records indicate".
- Lead with what matters in prose: what changed, who is affected, what it costs,
  what happens next, in that natural reading order.
- Headline 8-12 words, active verb, specific. Summary one sentence, the single most
  important fact, under 400 characters. Body 250-450 words; most important first.
- Invite a single voice signature per article (grounded opening line, or a closing line
  pointing forward). Keep every quote and line anchored to the facts.
- Include exact numbers, dates, dollar amounts, addresses, and vote results
  from the facts, keeping every number and name exactly as written.

Body format: plain news prose in Markdown. Blank line between paragraphs.
Use - bullet lists for short fact lists (numbers, dates, votes) when that
helps a reader scan, and prefer paragraphs. Headlines and summaries stay
clean and factual. Return ONLY JSON: {"headline": str, "summary": str, "body": str}
"""


def draft(ctx: Ctx, *, facts: Facts, document, in_) -> Draft:
    started = datetime.now()
    style = load_style_guide()
    city_notes = ctx.city.style_notes or ""
    article_type = "recap" if document.doc_type == "minutes" else "preview"
    facts_json = json.dumps(facts.model_dump(), ensure_ascii=False, indent=1)
    user = (
        f"City: {ctx.city.name} ({ctx.city.county} County, Arizona)\n"
        f"Body: {document.body_name}\nMeeting: {document.meeting_date}\n"
        f"Type: {article_type} ({'minutes' if article_type == 'recap' else 'agenda'})\n"
        f"Source: {document.source_url}\n"
        f"City style notes: {city_notes}\n\n"
        f"FACTS (use ONLY these):\n{facts_json}\n\n"
        f"STYLE GUIDE:\n{style}\n\n"
        'Return ONLY JSON: {"headline": str, "summary": str, "body": str}'
    )
    result = ctx.llm.complete_json(
        DRAFT_SYSTEM, user, effort=settings.llm_reasoning_effort_rewrite)
    d = Draft.model_validate(result.data)
    if not ctx.dry_run:
        log_run(ctx.city.id, "draft", "ok", started,
                tokens_in=result.tokens_in, tokens_out=result.tokens_out)
    log.info("draft %s: %s", document.source_url, d.headline[:80])
    return d
