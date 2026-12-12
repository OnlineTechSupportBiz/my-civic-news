# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""SQLAlchemy models mirroring the live MariaDB schema (utf8mb4).

The live `local_news` database already has these tables. Models here must stay in
sync with it; numbered SQL files in `migrations/manual/` are the only way the schema
changes, applied by hand with `mysql`. Never alter existing data.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    BINARY,
    DATETIME,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Boolean,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import SMALLINT as MYSQL_SMALLINT, BIGINT as MYSQL_BIGINT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


__table_args__ = {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}


class City(Base):
    __tablename__ = "cities"
    __table_args__ = __table_args__

    id: Mapped[int] = mapped_column(MYSQL_SMALLINT(unsigned=True), primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    county: Mapped[str] = mapped_column(String(60), nullable=False)
    platform: Mapped[str | None] = mapped_column(String(30), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    style_notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    status: Mapped[str] = mapped_column(
        SQLEnum("ready", "needs_adapter", "blocked", name="city_status"),
        nullable=False,
        default="needs_adapter",
    )
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(DATETIME, nullable=True)
    last_new_doc_at: Mapped[datetime | None] = mapped_column(DATETIME, nullable=True)


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (
        UniqueConstraint("city_id", "source_hash", name="uq_city_source"),
        Index("idx_city_status", "city_id", "status", "published_at"),
        __table_args__,
    )

    id: Mapped[int] = mapped_column(MYSQL_BIGINT(unsigned=True), primary_key=True)
    city_id: Mapped[int] = mapped_column(
        MYSQL_SMALLINT(unsigned=True),
        ForeignKey("cities.id"),
        nullable=False,
    )
    article_type: Mapped[str] = mapped_column(
        SQLEnum("preview", "recap", name="article_type"), nullable=False
    )
    body_name: Mapped[str] = mapped_column(String(120), nullable=False)
    meeting_date: Mapped[date] = mapped_column(DATETIME, nullable=False)
    source_urls: Mapped[list["SourceUrl"]] = relationship(
        back_populates="article", cascade="all, delete-orphan", order_by="SourceUrl.position"
    )
    source_hash: Mapped[int] = mapped_column(MYSQL_BIGINT(unsigned=True), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    headline: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(String(400), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        SQLEnum(
            "needs_review",
            "failed_check",
            "approved",
            "published",
            "rejected",
            name="article_status",
        ),
        nullable=False,
        default="needs_review",
    )
    check_notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DATETIME, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DATETIME, nullable=True)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    __table_args__ = (
        Index("idx_city_time", "city_id", "started_at"),
        __table_args__,
    )

    id: Mapped[int] = mapped_column(MYSQL_BIGINT(unsigned=True), primary_key=True)
    city_id: Mapped[int] = mapped_column(
        MYSQL_SMALLINT(unsigned=True),
        ForeignKey("cities.id"),
        nullable=False,
    )
    stage: Mapped[str] = mapped_column(
        SQLEnum("ingest", "extract", "draft", "check", name="run_stage"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        SQLEnum("ok", "error", "empty", name="run_status"), nullable=False
    )
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tokens_in: Mapped[int | None] = mapped_column(
        MYSQL_BIGINT(unsigned=True), nullable=True
    )
    tokens_out: Mapped[int | None] = mapped_column(
        MYSQL_BIGINT(unsigned=True), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(DATETIME, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DATETIME, nullable=True)


class SourceUrl(Base):
    __tablename__ = "source_urls"
    __table_args__ = (
        UniqueConstraint("article_id", "url", name="uq_article_url"),
        Index("idx_article_urls", "article_id", "position"),
        __table_args__,
    )

    id: Mapped[int] = mapped_column(MYSQL_BIGINT(unsigned=True), primary_key=True)
    article_id: Mapped[int] = mapped_column(
        MYSQL_BIGINT(unsigned=True), ForeignKey("articles.id"), nullable=False
    )
    url: Mapped[str] = mapped_column(String(700), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="document")
    label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    article: Mapped["Article"] = relationship(back_populates="source_urls")


from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from local_news.config import settings

_engine = None
_factory = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            settings.database_url,
            pool_pre_ping=True,
            pool_size=4,
            max_overflow=4,
        )
    return _engine


def get_session_factory():
    global _factory
    if _factory is None:
        _factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _factory
