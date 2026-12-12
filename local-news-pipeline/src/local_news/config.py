# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Environment-driven settings. Secrets only via env vars."""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="", env_file=".env", extra="ignore"
    )

    database_url: str = (
        ""
    )
    redis_url: str = ""
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_context_tokens: int = 1_000_000
    llm_output_tokens: int = 16_384
    llm_output_tokens_extract: int = 32_768
    llm_reasoning_effort: str = "low"
    # Drafting and rewriting are instruction-following, not deduction.
    llm_reasoning_effort_rewrite: str = "none"
    max_doc_pages: int = 200
    max_doc_chars: int = 2_000_000
    extract_chunk_chars: int = 120_000
    review_max_chars: int = 120_000
    prefetch_documents: int = 3
    readability_rewrite_grade: float = 9.0
    llm_temperature: float = 0.0
    llm_retries: int = 4
    # Read timeout per call. A 76-page agenda packet needs minutes, not seconds,
    # and a short read timeout turns a slow provider into a lost document.
    llm_timeout: float = 300.0
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"
    max_doc_bytes: int = 250 * 1024 * 1024
    requests_per_second: float = 1.0
    temp_dir: Path = Path("/tmp/local-news")


settings = Settings()
