# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Report publishing cadence per city so cron intervals can be set from data.

Run inside the project venv:

    .venv/bin/python tools/cadence_report.py

Prints one row per city with the article count, the meeting-date span, the mean gap
between meeting dates, the number of meetings in the last 90 days, and a suggested
interval bucket.
"""
from __future__ import annotations

import statistics
from datetime import date

from sqlalchemy import select

from local_news.db import Article, City, get_session_factory


def bucket(mean_gap: float, last_90: int) -> str:
    if last_90 >= 8 or mean_gap <= 2.5:
        return "daily"
    if mean_gap <= 4.5:
        return "2_day"
    if mean_gap <= 10:
        return "weekly"
    if mean_gap <= 21:
        return "biweekly"
    return "monthly"


def main() -> None:
    factory = get_session_factory()
    rows: list[tuple[str, int, date, date, float, int, str]] = []
    with factory() as session:
        cities = {c.id: c.slug for c in session.execute(select(City)).scalars()}
        articles = session.execute(
            select(Article.city_id, Article.meeting_date).order_by(Article.meeting_date)
        ).all()
    by_city: dict[int, list[date]] = {}
    for city_id, meeting_date in articles:
        if meeting_date:
            by_city.setdefault(city_id, []).append(meeting_date)

    for city_id, slug in cities.items():
        dates = sorted(by_city.get(city_id, []))
        if not dates:
            rows.append((slug, 0, date.min, date.min, 0.0, 0, "monthly"))
            continue
        gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
        mean_gap = statistics.mean(gaps) if gaps else 30.0
        horizon = dates[-1]
        last_90 = sum(1 for d in dates if (horizon - d).days <= 90)
        rows.append((slug, len(dates), dates[0], horizon, mean_gap, last_90, bucket(mean_gap, last_90)))

    rows.sort(key=lambda r: (r[6], r[4]))
    print(f"{'city':24}{'n':>4}{'first':>12}{'last':>12}{'gap':>7}{'90d':>5}  bucket")
    for slug, n, first, last, gap, last_90, buck in rows:
        first_s = first.isoformat() if n else "-"
        last_s = last.isoformat() if n else "-"
        print(f"{slug:24}{n:>4}{first_s:>12}{last_s:>12}{gap:>7.1f}{last_90:>5}  {buck}")

    counts: dict[str, int] = {}
    for row in rows:
        counts[row[6]] = counts.get(row[6], 0) + 1
    print("\ninterval totals:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))


if __name__ == "__main__":
    main()
