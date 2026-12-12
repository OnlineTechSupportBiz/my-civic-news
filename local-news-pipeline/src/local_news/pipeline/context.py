# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Pipeline context shared across stages."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime

from local_news.db import City, get_session_factory
from local_news.pipeline.llm import LlmClient
from local_news.pipeline.redis_store import FactsStore

log = logging.getLogger(__name__)


@dataclass
class Ctx:
    city: City
    dry_run: bool = False
    llm: LlmClient = field(default_factory=LlmClient)
    facts: FactsStore = field(default_factory=FactsStore)
    skipped_bytes: int = 0  # documents rejected by MAX_DOC_BYTES

    @property
    def session_factory(self):
        return get_session_factory()


def log_run(
    city_id: int,
    stage: str,
    status: str,
    started_at: datetime,
    error: str | None = None,
    tokens_in: int | None = None,
    tokens_out: int | None = None,
) -> None:
    from local_news.db import PipelineRun

    with get_session_factory()() as session:
        session.add(
            PipelineRun(
                city_id=city_id,
                stage=stage,
                status=status,
                error=(error or "")[:500] or None,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                started_at=started_at,
                finished_at=datetime.now(),
            )
        )
        session.commit()
