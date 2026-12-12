# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""CLI: run / backfill / prune / seed-cities."""
from __future__ import annotations

import argparse
import faulthandler
import os
import logging
import sys
from datetime import datetime, timedelta

from sqlalchemy import delete, select

from local_news.db import Article, City, PipelineRun, get_session_factory
from local_news.pipeline.run import run_cities, run_one_city
from local_news.seed import seed_cities

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    force=True,  # a library may have configured root first; without this, our
    # local_news.* INFO records are silently dropped and only httpx logs appear
)
if os.getenv("DEBUG_STACKS"):
    faulthandler.dump_traceback_later(90, repeat=True)

log = logging.getLogger("local_news.cli")


def _load_cities(slugs: list[str] | None, all_: bool) -> list[City]:
    with get_session_factory()() as session:
        q = select(City)
        if slugs:
            q = q.where(City.slug.in_(slugs))
        elif all_:
            q = q.where(City.enabled == 1)
        # detach rows before session closes
        rows = session.execute(q).scalars().all()
        for r in rows:
            session.expunge(r)
        return rows


def cmd_run(args) -> int:
    slugs = args.city if args.city else None
    cities = _load_cities(slugs, args.all)
    if not cities:
        print("No cities matched (enabled filter?). Use --city <slug>.")
        return 1
    since = datetime.now() - timedelta(days=args.days)
    if args.since:
        since = datetime.fromisoformat(args.since)
    results = run_cities(cities, since, workers=args.workers, dry_run=args.dry_run)
    for r in results:
        print(
            f"{r.slug}: articles={r.articles} failed_check={r.failed_check} "
            f"skipped_empty={r.skipped_empty} skipped_oversize={r.skipped_oversize} "
            f"error={r.error or '-'}"
        )
    return 0


def cmd_backfill(args) -> int:
    cities = _load_cities([args.city], False)
    if not cities:
        print(f"City not found: {args.city}")
        return 1
    since = datetime.fromisoformat(args.since)
    r = run_one_city(cities[0], since, dry_run=args.dry_run)
    print(f"{r.slug}: articles={r.articles} failed_check={r.failed_check} "
          f"skipped_oversize={r.skipped_oversize} error={r.error or '-'}")
    return 0


def cmd_prune(args) -> int:
    cutoff = datetime.now() - timedelta(days=30)
    with get_session_factory()() as session:
        runs_deleted = session.execute(
            delete(PipelineRun).where(PipelineRun.started_at < cutoff)
        ).rowcount
        arts_deleted = session.execute(
            delete(Article).where(
                Article.status.in_(["rejected", "failed_check"]),
                Article.created_at < cutoff,
            )
        ).rowcount
        session.commit()
    print(f"prune: pipeline_runs deleted={runs_deleted} articles deleted={arts_deleted}")
    return 0


def cmd_seed_cities(args) -> int:
    n = seed_cities()
    print(f"seed-cities: upserted {n}")
    return 0


def cmd_init_db(args) -> int:
    """Create any missing table on a fresh database. Idempotent, never drops anything."""
    from local_news.db import Base, get_engine

    Base.metadata.create_all(get_engine())
    print("init-db: schema is in place")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="local-news", description="Local news pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="run pipeline for one or all enabled cities")
    p_run.add_argument("--city", action="append", help="city slug (repeatable)")
    p_run.add_argument("--all", action="store_true", help="all enabled cities")
    p_run.add_argument("--workers", type=int, default=8)
    p_run.add_argument("--days", type=int, default=7, help="lookback window in days")
    p_run.add_argument("--since", help="ISO date/datetime instead of --days")
    p_run.add_argument("--dry-run", action="store_true")
    p_run.set_defaults(func=cmd_run)

    p_back = sub.add_parser("backfill", help="backfill one city from a date")
    p_back.add_argument("--city", required=True)
    p_back.add_argument("--since", required=True, help="ISO date, e.g. 2026-01-01")
    p_back.add_argument("--dry-run", action="store_true")
    p_back.set_defaults(func=cmd_backfill)

    p_prune = sub.add_parser("prune", help="apply 30-day retention rules")
    p_prune.set_defaults(func=cmd_prune)

    p_seed = sub.add_parser("seed-cities", help="load config/cities.yaml")
    p_seed.set_defaults(func=cmd_seed_cities)

    p_init = sub.add_parser("init-db", help="create missing tables on a fresh database")
    p_init.set_defaults(func=cmd_init_db)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
