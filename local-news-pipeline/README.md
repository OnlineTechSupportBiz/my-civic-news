<!-- Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved. -->
# local-news-pipeline

Turns Arizona municipal public records into plain-language news stories.

For each city it polls the council's agenda page or API, downloads the meeting packet,
extracts the facts worth reporting, drafts a short news story from those facts, reviews the
draft against the original document, and stores the result in MariaDB as `needs_review` so
a human can approve it. Nothing is published automatically.

92 Arizona cities and towns are configured, across roughly 30 portal platforms (Legistar,
Granicus, CivicClerk, CivicPlus AgendaCenter, DestinyHosted, Hyland AgendaOnline, IQM2,
eSCRIBE, PrimeGov, BoardDocs and a pile of one-off city sites).

## Requirements

- Python 3.11 or newer (3.14 recommended; 3.15 loses the optional OCR tier)
- MariaDB 10.6+ or MySQL 8 (utf8mb4)
- An OpenAI-compatible chat completions endpoint (OpenAI, OpenRouter, LiteLLM, Ollama,
  vLLM, anything that speaks `/v1/chat/completions`) with a long context window
- No Redis, no browser automation, no desktop app required to start

Everything the pipeline needs comes from pip. `scrapling` is used as a **library**, not as
an MCP server, so the pipeline runs headless from cron on any host: nothing about it
depends on an editor or agent being open.

## Install

```bash
git clone https://github.com/OnlineTechSupportBiz/my-civic-news
cd my-civic-news/local-news-pipeline
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e .
```

`python3 tools/host_check.py` prints what the host can and cannot run (wheels, optional
OCR tier, optional browser tier, database cache tables). Exit code 0 means the core tier
works.

## Configure

```bash
cp .env.example .env
$EDITOR .env
```

The only settings you must fill in:

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL` | `mysql+pymysql://user:pass@host:3306/local_news` |
| `LLM_BASE_URL` | `https://api.example.com/v1` (no trailing `/chat/completions`) |
| `LLM_API_KEY` | key for that endpoint |
| `LLM_MODEL` | model name |

Everything else has a working default. `.env` is read by both the CLI and the cron
bootstrap, and a real environment variable wins over it.

Redis is optional: with `REDIS_URL` unset the extracted text/facts cache lives in the
pipeline database (`pipeline_cache`, `pipeline_cache_set`, created on demand).

## Database

```bash
.venv/bin/python -m local_news.cli init-db       # create missing tables, never drops
.venv/bin/python -m local_news.cli seed-cities   # load config/cities.yaml
```

`init-db` is idempotent, so it is safe against an existing database. `migrations/manual/`
holds numbered SQL files for changes the ORM cannot express (comments, tokens, cache
tables); they are applied by hand with `mysql` and only matter if you are upgrading an older
install.

## Run once

```bash
.venv/bin/python -m local_news.cli run --city mesa --days 7
.venv/bin/python -m local_news.cli run --all --days 7 --workers 8
.venv/bin/python -m local_news.cli backfill --city phoenix --since 2026-01-01
.venv/bin/python -m local_news.cli prune
```

`--dry-run` on `run` and `backfill` lists what would be processed and downloads nothing.
`prune` applies the 30-day retention rule to `pipeline_runs` and to rejected or
`failed_check` articles.

## Background runs

Five entry points, one per polling bucket, live in `cron/`. They are plain scripts that
create `.venv` if it is missing, install `requirements.txt` when it changed, then run one
subprocess per city from `config/intervals.yaml`.

```bash
python3 tools/install_cron.py            # install / update the crontab block
python3 tools/install_cron.py --print    # show the result, change nothing
```

All five buckets poll **every 2 days**, staggered one hour apart (05:15, 06:15, 07:15,
08:15, 09:15 by default). The bucket name only describes how often that city's council
meets, which is what sets `lookback_days`; the poll cadence is the same for all of them, so
a missed tick can never skip a meeting. A batch lock in `cron/common.py` serialises the
buckets, so a tick that starts while another one is still running waits rather than
scraping alongside it.

Move a city between buckets by editing `config/intervals.yaml`. `tools/cadence_report.py`
shows the meeting cadence behind the current split and `tools/build_intervals.py`
regenerates the file from the database.

Logs: `logs/cron-<bucket>.log`, one line per start, finish and failure.

## Output

Articles land in `articles` with `status = needs_review`, a Markdown body, and one row per
source link in `source_urls` (the primary document is position 0). `check_notes` holds the
reviewer's notes from the last pass: numbers, dates and votes it could not find in the
source, plus a readability grade.

`config/style_guide.md` is the writing brief. `config/intervals.yaml` is the schedule split.
Both are meant to be edited.

## Optional tiers

- **Browser tier** (`requirements-browser.txt`) - three portals serve their agenda list
  through a JavaScript challenge (St. Johns, Parker, Superior). Without it those cities log
  a failure and the rest of the batch carries on. Install with
  `INSTALL_BROWSERS=1` on the first cron run, or by hand:
  `.venv/bin/pip install -r requirements-browser.txt && .venv/bin/playwright install chromium`
- **OCR tier** (`requirements-ocr.txt`) - only for image-only PDFs (Winkelman, Pima, Duncan,
  some packets). `onnxruntime` lags new CPython releases, so a host without a matching wheel
  simply runs without OCR.

## Layout

```
config/          cities.yaml, intervals.yaml, style_guide.md
cron/            one entry point per bucket, cron/common.py bootstrap, crontab template
migrations/      numbered SQL, applied by hand
src/local_news/  adapters/ (one module per portal), pipeline/ (fetch, extract, draft,
                 review, store), cli.py, db.py, config.py, seed.py, style.py
tools/           host_check, install_cron, reprocess_doc, clear_hashes, cadence_report,
                 build_intervals, browser_doctor, readability_backfill
```

Adding a city is one YAML row plus, when its portal has no adapter yet, one module in
`src/local_news/adapters/` exposing an `Az<City>Adapter` class.

## License

MIT. See `LICENSE`.
