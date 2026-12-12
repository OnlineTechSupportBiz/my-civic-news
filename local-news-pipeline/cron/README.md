<!-- Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved. -->
# Cron

Five entry points in this directory, one per polling bucket. Install them with
`python3 tools/install_cron.py`, which fills in this checkout's path and keeps whatever
else is in the crontab. Each is a plain Python
script you can point cron at with the host's own `python3`: it creates `.venv`, installs
`requirements.txt` into it, then runs the pipeline for the cities listed for that interval
in `config/intervals.yaml`.

| Script | Interval (lookback) | Crontab |
| --- | --- | --- |
| `cron/daily.py` | 3 days | `15 5 */2 * *` |
| `cron/2_day.py` | 6 days | `15 6 */2 * *` |
| `cron/weekly.py` | 12 days | `15 7 */2 * *` |
| `cron/biweekly.py` | 22 days | `15 8 */2 * *` |
| `cron/monthly.py` | 120 days | `15 9 */2 * *` |

All five buckets are polled **every 2 days, one hour apart**. The interval name only
describes how often the city's meetings happen, which is what sets `lookback_days`; the
poll itself is the same cadence for every bucket, so a missed tick can never skip a
meeting. The one hour only spaces the *starts*: `cron/common.py` also takes a single
batch lock, so a tick that finds another bucket still running waits for it instead of
scraping at the same time (give up after `CRON_BATCH_WAIT` seconds, default 12h).

`*/2` on day-of-month means 1, 3, 5 ... 31, so a 31 day month runs the 31st and the 1st
back to back. That is harmless: the source hash dedupe skips documents the extra tick
already saw.

The file names match the interval keys in `config/intervals.yaml`. `cron/common.py` holds the
bootstrap they all share.

```
15 5 */2 * *   /usr/bin/python3 /home/USER/pipeline/cron/daily.py    >> /home/USER/pipeline/logs/cron.out 2>&1
15 6 */2 * *   /usr/bin/python3 /home/USER/pipeline/cron/2_day.py    >> /home/USER/pipeline/logs/cron.out 2>&1
15 7 */2 * *   /usr/bin/python3 /home/USER/pipeline/cron/weekly.py   >> /home/USER/pipeline/logs/cron.out 2>&1
15 8 */2 * *   /usr/bin/python3 /home/USER/pipeline/cron/biweekly.py >> /home/USER/pipeline/logs/cron.out 2>&1
15 9 */2 * *   /usr/bin/python3 /home/USER/pipeline/cron/monthly.py  >> /home/USER/pipeline/logs/cron.out 2>&1
```

`/usr/bin/python3` only has to be 3.11 or newer; the script re-executes itself with
`.venv/bin/python` and never installs into system Python.

**Use 3.14.x.** Everything including OCR installs there. 3.15 works for the core tier but
`onnxruntime` has no 3.15 wheel yet, so scan-only packets lose OCR. If the host's `python3`
is older than 3.11, install an interpreter in user space and point cron at it:

```
curl -LsSf https://astral.sh/uv/install.sh | sh
~/.local/bin/uv python install 3.14.10
# then use ~/.local/share/uv/python/cpython-3.14.10-linux-x86_64-gnu/bin/python3.14 in the crontab
```

`requirements.txt` is the core tier and every entry has a wheel on 3.11 through 3.15.
`requirements-ocr.txt` (RapidOCR, only for scan-only packets) is installed separately and
**may fail on the newest CPython**: onnxruntime publishes wheels a release or two behind, so
a 3.15 host logs "OCR packages unavailable here, running without OCR" and carries on.
`SKIP_OCR=1` skips the attempt entirely.

## Environment

Cron starts with an empty environment, so the variables must be set in the crontab itself
(or the host's panel). `.env` in the project root is read as a fallback, and the real
environment wins over it.

Times in the crontab are wall clock on the host. Debian's `cron` (3.0pl1) ignores `CRON_TZ`,
so a `CRON_TZ=UTC` line installs and does nothing; convert by hand if you want UTC slots.
Do not write an assignment with an empty value (`REDIS_URL=`): this cron rejects it with
`bad minute` and refuses the whole file.

```
DATABASE_URL=mysql+pymysql://user:pass@localhost:3306/local_news
LLM_BASE_URL=https://your-llm-endpoint/v1
LLM_API_KEY=...
LLM_MODEL=...
```

Everything else has a working default. **Redis is optional**: if `REDIS_URL` is unset or
unreachable, the facts cache and the processed-hash set are kept in the pipeline database
instead (`pipeline_cache` and `pipeline_cache_set`, created by
`migrations/manual/0011_pipeline_cache.sql`). No extra service needed.

On a host with no Redis, leave `REDIS_URL` out of the crontab entirely: the setting already
defaults to `""`, which means the database backend. Do not write `REDIS_URL=` with nothing
after the `=`: Vixie cron (Ubuntu's `cron` 3.0pl1) rejects an assignment with an empty value
and refuses the whole crontab with `bad minute`. `REDIS_URL=""` installs, but the quotes end
up in the value and cost a failed connect per city run.

The three ports behind a JavaScript challenge (St. Johns, Parker, Superior) need a real
browser, and a shared host usually also needs the system libraries for it installed in the
account plus `LD_LIBRARY_PATH` in the crontab. See `cron/DEPLOY.md`. The adapters add `--no-sandbox` and `--disable-dev-shm-usage`
themselves (`adapters/_browser.py`, override with `SCRAPLING_EXTRA_FLAGS`); scrapling's own
default argument list omits both and the sandbox cannot start on hosts without unprivileged
user namespaces. Set `INSTALL_BROWSERS=1` once to install `requirements-browser.txt` (the
`scrapling[fetchers]` extra, without which scrapling's stealth engine cannot import) and
Chromium; without it those cities log a failure and the rest of the batch carries on.

## Behaviour

- One `local_news.cli run --city <slug> --days <lookback>` subprocess per city, so a bad
  portal fails alone and the batch continues.
- A lock file (`logs/.cron-<interval>.lock`) makes a tick that overlaps the previous one
  exit immediately instead of running twice. A second lock (`logs/.cron-batch.lock`)
  serialises the buckets against each other, so two intervals never scrape at once.
- Logs: `logs/cron-<interval>.log`, one line per start, per finish (with the pipeline's
  own summary line and elapsed seconds), and per failure.
- Exit code is 1 when any city failed, 0 otherwise, so cron mail tells you something.
- Dependencies are reinstalled only when `requirements.txt` or `pyproject.toml` changes
  (hash stamped in `.venv/.requirements.sha256`) **or** when the venv can no longer
  `import local_news`. The editable install writes an absolute path into a `.pth`, so a
  copied or rebuilt venv keeps a valid stamp while the package stops importing; the import
  check catches that and reinstalls instead of failing every city with
  `ModuleNotFoundError`.

## Changing the schedule

`config/intervals.yaml` is generated from the data by
`tools/build_intervals.py` (mean gap between meeting dates, polling at about half the
gap) and is meant to be edited by hand afterwards. Move a slug between intervals, or
change `lookback_days` for a whole interval, and the next tick picks it up. Re-run
`tools/cadence_report.py` to see the cadence behind the current split.

## Manual runs

```
.venv/bin/python cron/weekly.py                        # normal
CRON_DRY_RUN=1 python3 cron/weekly.py                  # print the city list and stop
CRON_ONLY_CITIES=mesa,phoenix python3 cron/daily.py    # a couple of cities only
```
