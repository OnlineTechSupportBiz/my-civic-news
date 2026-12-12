# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""seed-cities: load config/cities.yaml into the cities table."""
from __future__ import annotations

import logging
from pathlib import Path

import yaml
from sqlalchemy import select

from local_news.config import settings
from local_news.db import City, get_session_factory

log = logging.getLogger(__name__)

CITIES_YAML = Path(__file__).resolve().parents[2] / "config" / "cities.yaml"


def seed_cities(path: Path = CITIES_YAML) -> int:
    data = yaml.safe_load(path.read_text())
    defaults = data.get("defaults", {}) or {}
    created = 0
    updated = 0
    with get_session_factory()() as session:
        for row in data.get("cities", []):
            slug = row["slug"]
            existing = session.execute(
                select(City).where(City.slug == slug)
            ).scalar_one_or_none()
            merged = {**defaults, **row}
            if existing is None:
                session.add(
                    City(
                        slug=slug,
                        name=row["name"],
                        county=row["county"],
                        platform=merged.get("platform"),
                        source_url=merged.get("source_url"),
                        style_notes=merged.get("style_notes"),
                        status=merged.get("status") or "needs_adapter",
                        enabled=bool(merged.get("enabled") or False),
                    )
                )
                created += 1
            else:
                for field in ("platform", "source_url", "style_notes", "status", "enabled"):
                    val = merged.get(field)
                    if val is not None:
                        setattr(existing, field, val if field != "enabled" else bool(val))
                updated += 1
        session.commit()
    log.info("seed-cities: created %d updated %d", created, updated)
    return created + updated
