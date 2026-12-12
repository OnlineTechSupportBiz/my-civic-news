# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Redis store for facts + processed-hash set.

Facts live only in Redis (7-day TTL) keyed by source hash. No raw text or
facts are stored in MariaDB or on disk long-term.
"""
from __future__ import annotations

import json

import redis as redis_lib

from local_news.config import settings
from local_news.db import get_engine
from local_news.pipeline.schemas import Facts

FACTS_TTL_SECONDS = 7 * 24 * 60 * 60
PROCESSED_SET = "local_news:processed_hashes"


class DbCache:
    """The Redis subset we use, kept in the pipeline database instead of a Redis server.

    Two tables (see migrations/manual/0011_pipeline_cache.sql): `pipeline_cache` for the
    text and facts values with an optional `expires_at`, and `pipeline_cache_set` for the
    processed-hash set. Same method names the store calls, so nothing above this layer
    knows which backend it is talking to.
    """

    def __init__(self) -> None:
        self._engine = get_engine()
        self._ensure_tables()
        self._purge_expired()

    def _exec(self, sql: str, **params):
        from sqlalchemy import text

        with self._engine.begin() as conn:
            return conn.execute(text(sql), params)

    def _ensure_tables(self) -> None:
        self._exec(
            "CREATE TABLE IF NOT EXISTS pipeline_cache ("
            " k VARCHAR(191) NOT NULL PRIMARY KEY,"
            " v LONGTEXT NOT NULL,"
            " expires_at DATETIME NULL,"
            " KEY idx_expires (expires_at)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        )
        self._exec(
            "CREATE TABLE IF NOT EXISTS pipeline_cache_set ("
            " k VARCHAR(191) NOT NULL,"
            " m VARCHAR(191) NOT NULL,"
            " PRIMARY KEY (k, m)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        )

    def _purge_expired(self) -> None:
        try:
            self._exec("DELETE FROM pipeline_cache WHERE expires_at IS NOT NULL AND expires_at < UTC_TIMESTAMP()")
        except Exception:  # noqa: BLE001 - housekeeping must never block a run
            pass

    def setex(self, k: str, seconds: int, v: str) -> None:
        self.set(k, v, ex=seconds)

    def set(self, k: str, v: str, ex: int | None = None) -> None:
        if ex:
            self._exec(
                "REPLACE INTO pipeline_cache (k, v, expires_at) "
                f"VALUES (:k, :v, UTC_TIMESTAMP() + INTERVAL {int(ex)} SECOND)",
                k=k,
                v=v,
            )
            return
        self._exec(
            "REPLACE INTO pipeline_cache (k, v, expires_at) VALUES (:k, :v, NULL)", k=k, v=v
        )

    def get(self, k: str) -> str | None:
        row = self._exec(
            "SELECT v FROM pipeline_cache WHERE k = :k "
            "AND (expires_at IS NULL OR expires_at > UTC_TIMESTAMP())",
            k=k,
        ).first()
        return row[0] if row else None

    def delete(self, k: str) -> int:
        return int(self._exec("DELETE FROM pipeline_cache WHERE k = :k", k=k).rowcount or 0)

    def sadd(self, k: str, m: str) -> None:
        self._exec("INSERT IGNORE INTO pipeline_cache_set (k, m) VALUES (:k, :m)", k=k, m=m)

    def srem(self, k: str, m: str) -> int:
        return int(
            self._exec("DELETE FROM pipeline_cache_set WHERE k = :k AND m = :m", k=k, m=m).rowcount or 0
        )

    def sismember(self, k: str, m: str) -> bool:
        return (
            self._exec(
                "SELECT 1 FROM pipeline_cache_set WHERE k = :k AND m = :m LIMIT 1", k=k, m=m
            ).first()
            is not None
        )


def clear_processed(k: str = PROCESSED_SET) -> int:
    """Drop the processed-hash set (or one named set) from whichever backend is live."""
    cache = get_redis()
    if hasattr(cache, "delete") and isinstance(cache, DbCache):
        return cache.delete(k)
    return int(cache.delete(k) or 0)


def get_redis() -> object:
    """Redis when the host has one, the pipeline database when it does not."""
    url = (settings.redis_url or "").strip()
    if url:
        try:
            client = redis_lib.Redis.from_url(url, decode_responses=True, socket_connect_timeout=2)
            client.ping()
            return client
        except Exception:  # noqa: BLE001 - any connection problem means "no redis here"
            import logging

            logging.getLogger(__name__).warning(
                "redis unreachable at %s, using the database cache instead", url
            )
    return DbCache()


class FactsStore:
    def __init__(self, client=None) -> None:
        self._r = client or get_redis()

    def put(self, source_hash: bytes, facts: Facts) -> None:
        self._r.setex(
            f"facts:{hex(source_hash)}",
            FACTS_TTL_SECONDS,
            facts.model_dump_json(),
        )

    def get(self, source_hash: bytes) -> Facts | None:
        raw = self._r.get(f"facts:{hex(source_hash)}")
        return Facts.model_validate_json(raw) if raw else None

    def delete(self, source_hash: bytes) -> None:
        self._r.delete(f"facts:{hex(source_hash)}")

    def get_text(self, source_hash: bytes) -> str | None:
        return self._r.get(f"text:{hex(source_hash)}")  # type: ignore[return-value]

    def put_text(self, source_hash: bytes, text: str) -> None:
        self._r.set(f"text:{hex(source_hash)}", text, ex=FACTS_TTL_SECONDS)

    def is_processed(self, source_hash: bytes) -> bool:
        return bool(self._r.sismember(PROCESSED_SET, hex(source_hash)))

    def mark_processed(self, source_hash: bytes) -> None:
        self._r.sadd(PROCESSED_SET, hex(source_hash))

    def is_article_stored(self, source_hash: bytes, city_id: int) -> bool:
        from sqlalchemy import select

        from local_news.db import Article, get_session_factory

        with get_session_factory()() as session:
            row = session.execute(
                select(Article.id).where(
                    Article.city_id == city_id,
                    Article.source_hash == source_hash,
                )
            ).first()
            return row is not None
