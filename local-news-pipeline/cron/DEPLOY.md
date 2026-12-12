<!-- Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved. -->
# Deploying locally

## 6. Crontab

Install with `python3 tools/install_cron.py`; the block below is what it writes on this
host. Settings stay in `.env`, not here.

```
15 5 */2 * *   /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/cron/daily.py    >> /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/logs/cron.out 2>&1
15 6 */2 * *   /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/cron/2_day.py    >> /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/logs/cron.out 2>&1
15 7 */2 * *   /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/cron/weekly.py   >> /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/logs/cron.out 2>&1
15 8 */2 * *   /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/cron/biweekly.py >> /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/logs/cron.out 2>&1
15 9 */2 * *   /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/cron/monthly.py  >> /home/ray/PhpProjects/mycivicnews.com/local-news-pipeline/logs/cron.out 2>&1
```

Times are wall clock on the host. Debian's cron is 3.0pl1 and ignores `CRON_TZ`, so do
not add it expecting UTC: a `CRON_TZ=UTC` line installs fine and changes nothing. All five
buckets poll every 2 days an hour apart, and `cron/common.py` also holds a batch lock, so
a tick that starts while another bucket is still running waits for it. `REDIS_URL` and
`LD_LIBRARY_PATH` are absent on purpose, because Vixie cron rejects an empty assignment.
`REDIS_URL` already defaults to `""` (database cache). The template is `cron/crontab.txt`.

## 7. After the first week

- `logs/cron-*.log` should show `done <city> ...` per city and one `run complete` line.
- An `error=` or `FAIL` line names the city; the batch keeps going on purpose.
- Whole-city failure with `ModuleNotFoundError` means a tier is half installed, re-run
  `tools/host_check.py`.
- `skipped_empty=1` on a document with text is a bad extract, not an empty file.

## Undo

`crontab -e` and delete the five lines. The venv and logs are inert without them.
