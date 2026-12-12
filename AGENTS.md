<!-- Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved. -->
# Notes for an AI assistant

Read this before changing anything. It describes the repo as it is, so a fork can be
extended without rediscovering the shape of it.

## What is here

Two halves of one site, plus docs.

- `local-news-pipeline/` - Python. Polls a city portal, downloads the packet, extracts
  facts, drafts a story, runs one editor pass against the source, stores it in MariaDB as
  `needs_review`.
- `local-news-app/` - plain PHP MVC behind `public_html/index.php`. The app code sits
  outside the docroot; `public_html/` holds only the front controller and assets.
- `docs/screenshots/` - the images in the root README.

## Adding a city

1. One row in `local-news-pipeline/config/cities.yaml`: slug, name, county, platform,
   source_url, enabled.
2. If the platform is new, one module in `local-news-pipeline/src/local_news/adapters/`
   named `az_<city>.py` (no spaces) exposing `Az<City>Adapter` with
   `list_new_documents(since)` and `fetch(document)`. Platforms that already have an
   adapter are reused from `config/cities.yaml` alone.
3. `.venv/bin/python -m local_news.cli seed-cities` then
   `.venv/bin/python -m local_news.cli run --city <slug> --days 30 --dry-run`.

Research the portal before writing the adapter. Leave `platform` empty and the city
disabled when the portal is unknown, rather than guessing.

## Conventions

- Adapter classes are `{State}{City}Adapter`, files `az_<city>.py`. No city logic outside
  config and adapters.
- Every new file starts with the copyright header used across the repo.
- American English in code, comments, copy and prompts.
- LLM prompts are positive phrasing only: say what to build, not what to avoid. This is a
  deliberate house rule, not style.
- Site copy, prompts and docs use no em dashes.
- Articles are Markdown. The PHP front end renders them with CommonMark, `html_input=strip`.
- New article rows default to `needs_review`. Publishing is a human action.

## Commands worth knowing

```bash
python3 tools/host_check.py                    # what this host can run
.venv/bin/python -m local_news.cli init-db     # create missing tables, never drops
.venv/bin/python -m local_news.cli seed-cities
.venv/bin/python -m local_news.cli run --city mesa --days 7 --dry-run
.venv/bin/python -m local_news.cli prune
python3 tools/install_cron.py                  # cron block for the five buckets
```

## Pitfalls

- Dedupe keys on `mmh3(raw bytes + url + meeting_date)`. A portal that regenerates its PDF
  per request (CivicClerk) will look like a new document on every run, so a failed document
  is retried with `tools/reprocess_doc.py <city> <fileId> <YYYY-MM-DD>` rather than by
  rerunning the city.
- Packets over `max_doc_pages` (200) are skipped and logged. Some councils really do publish
  200 page packets; the limit protects the run, not the reader.
- Adapters currently drop rows labelled cancellation or canceled, so a cancelled meeting
  produces no article. Keep that in mind before promising correction coverage.
- `REDIS_URL` is optional. Unset means the facts cache and processed-hash set live in
  `pipeline_cache` and `pipeline_cache_set` in the same database.
- The editor pass runs once, not in a loop. It rewrites the draft against the document text
  and its notes are shown to the human reviewer.
- Do not edit `local-news-app/app/vendor/`, `.venv/`, `backups/` or `logs/`.
