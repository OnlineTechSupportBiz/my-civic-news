<!-- Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved. -->
<div align="center">

# My Civic News

**Turn your county's public meetings into a news site people actually read.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

</div>

![The My Civic News homepage: a lead story, a live rail of what just broke, and a search pill that scopes to any city](docs/screenshots/home.png)

## Your council voted last night. Nobody wrote about it.

Every town in America publishes its agenda, its packet, its budget, its minutes. They are 80
page PDFs full of line items, and almost nobody reads them. So the meeting happens, money
moves, and the only account anyone gets is a two line notice nobody sees.

This project reads the packets for you. It pulls the public record, finds what actually
matters in it, writes a short story a normal person can follow, checks its own work against
the source, then drops it in an editor's queue. You approve it. It goes live.

It ships with **92 Arizona cities and towns** already wired up, across roughly **30
different government portal platforms**. That is not the point though. The point is that it
is a **template you can fork for your own state or county** and hand to an AI assistant to
extend. More on that below.

## What it does

- **Finds the meeting.** Agendas, packets and minutes, from whatever portal your city uses,
  on a schedule, forever.
- **Writes the story.** A few hundred words, plain English, 8th grade reading level, no
  invented numbers, no filler. Every claim traceable to the document.
- **Checks itself.** A reviewer pass rereads the draft against the source, fixes what
  drifted, and flags anything it could not confirm.
- **Hands you the wheel.** Nothing publishes itself. You get a queue, a link to the
  original PDF, and one click.

## See it

One story, the way a reader gets it. Meeting date, plain summary, the body, the source
documents, share and comments:

![An article page](docs/screenshots/article.png)

Pick a city and you get that town's whole record, newest meeting first:

![A city page](docs/screenshots/city.png)

Search understands quotes, and it scopes to the city you pick:

![Search results](docs/screenshots/search.png)

The editor queue, where every story waits for a human. Status counts, filters, and the
reviewer's notes listed right on the card:

![The article review queue](docs/screenshots/admin-queue.png)

Each draft opens with the field that matters, plus a link to the original document so you
can check the date yourself:

![Reviewing one article](docs/screenshots/admin.png)

Every run of the pipeline is logged, so you can see which town posted something and which
one is late:

![Pipeline runs](docs/screenshots/admin-pipeline.png)

And it works on a phone, because that is where people read:

<img src="docs/screenshots/mobile-home.png" width="360" alt="The site on a phone">

## How it works

One loop, four steps, no babysitting:

1. **Fetch.** The pipeline asks your city's portal what is new since the last run.
2. **Read.** It pulls out the facts: who, what, how much, when, which vote.
3. **Write.** It drafts the story, then a reviewer pass rereads the draft against the
   original pages and repairs anything that does not match.
4. **Review.** The draft lands in the admin queue as **needs review**. You approve, edit or
   reject. Approved stories appear on the site, in the RSS feed and in the sitemap.

Then it runs itself, every two days per bucket, staggered, on a cheap VPS.

## Fork it for your state

This is the part that makes it a template rather than a product.

Every city is **one line of YAML** plus, if its portal is new to you, **one small adapter
file**. There are already 92 worked examples covering the platforms most American
municipalities use: Legistar, Granicus, CivicPlus, CivicClerk, DestinyHosted, Hyland,
PrimeGov, BoardDocs, IQM2, eSCRIBE, and a pile of one-off city websites.

So the workflow for a new state is:

1. Fork the repo.
2. Tell your AI assistant: *"Find the council agenda pages for these 20 cities in Ohio and
   add an adapter for each portal. Follow the pattern in `src/local_news/adapters/`."*
3. Run the pipeline once with `--dry-run` to see what it found.
4. Fix the handful that need a human eye, which the assistant can usually do from the log.

You do not need to know Python. You need to know what a city council packet looks like, and
you need an assistant that can read a stack trace. The repo is written for exactly that: one
file per portal, no clever shared abstractions to untangle, a `tools/host_check.py` that
tells a fresh machine what it is missing, and an **[AGENTS.md](AGENTS.md)** that briefs your
assistant on the layout, the conventions and the traps before it touches anything.

The same goes for the other direction. County commissions, school boards, water districts,
planning and zoning. If it publishes a PDF on a schedule, it fits.

## Everything a news site needs

Not a demo, not a notebook. The whole thing.

<table>
<tr><td width="50%">

**Reader side**

- City and state pages, top stories, latest
- Full text search with quoting, scoped by city
- Article pages with markdown bodies and source links
- Comments, with edits and moderation
- Email newsletter: subscriber list, drafts, one click send
- RSS feed, sitemap, robots, social cards
- Passwordless sign in, magic links, remember me
- Reader timezones, so dates make sense everywhere
- Cached article pages, quick on a small box
- No paywall, no trackers, no third party scripts

</td><td width="50%">

**Editor side**

- Card based review queue with filters
- Status counts and a plain explanation of each status
- Meeting date correction, right on the card
- Source document links beside every draft
- The reviewer's notes, visible before you publish
- Pipeline run history per city
- Newsletter and subscriber management
- Delete, and the document can be drafted again
- Solid red destructive actions, because deleting is scary
- Every story starts as needs review, always

</td></tr>
</table>

## Getting it running

You need three things: **PHP 8.2+**, **Python 3.11+**, and **MySQL 8 or MariaDB 10.6**. Plus
an API key for any OpenAI compatible model (OpenAI, OpenRouter, a local Ollama, whatever you
already pay for). No Redis, no Docker, no browser daemon, no message queue.

```bash
git clone https://github.com/OnlineTechSupportBiz/my-civic-news
cd my-civic-news

# the pipeline: fetches, reads, writes
cd local-news-pipeline
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install -e .
cp .env.example .env      # four lines: database, model endpoint, key, model name
.venv/bin/python -m local_news.cli init-db
.venv/bin/python -m local_news.cli seed-cities
.venv/bin/python -m local_news.cli run --city mesa --days 7
cd ..

# the site
cd local-news-app && composer install && cd ..
cp local-news-app/.env.example local-news-app/.env
php local-news-app/app/cron/health.php     # checks the database, cache, mail and sign in
php -S 127.0.0.1:8767 -t public_html dev-router.php
```

Open `http://127.0.0.1:8767`, approve a story in `/admin`, and it is on the front page.

One command puts the pipeline on a schedule:

```bash
python3 local-news-pipeline/tools/install_cron.py
```

The detailed docs live with each half: **[the pipeline](local-news-pipeline/README.md)** and
**[the site](local-news-app/README.md)**. Both are blunt about the failure modes, because a
new install always hits them.

## Good to know

- **It does not invent numbers.** The reviewer pass compares every figure, date, address and
  vote in the draft against the original document, and shows its notes to the editor.
- **It does not publish on its own.** Every story is needs review until a human says so.
- **It skips what it cannot read.** Giant packets, broken scans and dead portals get logged
  and skipped, not retried forever.
- **It is cheap to run.** A small VPS and one model call per document. Most cities produce
  two stories a month.
- **It is honest about the AI.** Human approval, source links, and a visible check on every
  story before it goes out.

## Security

Three scanners, run against this repo and its deps, then against the site with a dev server
up. Everything actionable they found is fixed, and the commands are below so you can repeat
the whole thing on your own fork.

**Result of the last run:** semgrep 517 rules over 253 files, 3 findings, all reviewed and
false positives. Trivy 0 vulnerabilities, 0 secrets, 0 misconfigurations. OWASP ZAP baseline
0 FAIL, 12 WARN, 56 PASS.

### What the scans caught, and what was done

- **PHP version disclosure.** `X-Powered-By` is now removed in `Security::headers()` and in
  `.htaccess`.
- **Inline scripts breaking the CSP.** `script-src` is `'self'` with no `unsafe-inline`. The
  five `onclick=` handlers were moved to delegated `data-confirm` / `data-popup` listeners in
  `assets/js/app.js`.
- **Missing isolation headers.** `Cross-Origin-Opener-Policy` and
  `Cross-Origin-Resource-Policy` are sent on every response and every static file.
- **Path traversal in the dev router.** `dev-router.php` now bounds the resolved path with
  `realpath()` plus a `WEB_ROOT` prefix check before serving anything.
- **Two vulnerable packages.** `league/commonmark` 2.10.12 and `phpmailer/phpmailer` 7.5, which
  cleared 11 advisories: a ReDoS in markdown parsing and a header injection in mail.
- **No secrets in the tree.** `.env` is git ignored, `.env.example` holds placeholders, and
  the secret scanner comes back clean.

The baseline every response gets: `X-Content-Type-Options: nosniff`, `X-Frame-Options:
SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`, a `Permissions-Policy` that
turns off geolocation, microphone and camera, HSTS on HTTPS, and a CSP of
`default-src 'self'` with `object-src 'none'` and `frame-ancestors 'self'`.

### What still shows up, and why it is fine

- **CSP `style-src 'unsafe-inline'`.** The templates use 34 `style="..."` attributes. They
  are static, not user input.
- **SRI missing on Google Fonts.** The stylesheet URL is versioned and Google publishes no stable
  hash. Self host the fonts if that matters to you.
- **No `Cross-Origin-Embedder-Policy`.** Adding `require-corp` breaks the Google Fonts
  stylesheet, which sends no CORP header. Deliberate trade.
- **semgrep: 2 non-literal redirect, 1 non-literal import.** `Controller::redirect()` funnels
  through `Security::safeRedirect()`, which requires a leading `/`, rejects `//`, `/\` and
  control characters. `tools/host_check.py` imports from the fixed `TIERS` constant.
- **ZAP: 12 WARN.** SRI, COEP, CORP on static assets, cookie flags on the dev server, unix
  timestamps in `Expires` headers, and two false positives: an article that contains the
  words "under construction" and a doc comment in `app.js`.

### Run the scans yourself

```bash
# 1. static analysis for Python and PHP. Respects .gitignore, so logs, the page cache
#    and vendor stay out of the results
docker run --rm -v "$PWD:/src" semgrep/semgrep:latest semgrep scan --config=auto \
  --exclude=local-news-app/app/vendor --exclude=local-news-pipeline/.venv .

# 2. dependencies, secrets and server config
docker run --rm -v "$PWD:/src" aquasec/trivy:latest fs /src \
  --scanners vuln,secret,misconfig \
  --skip-dirs local-news-app/app/vendor --skip-dirs local-news-pipeline/.venv

# 3. python packages. requirements.txt uses version floors, so scan what is installed
local-news-pipeline/.venv/bin/pip freeze > /tmp/pyfreeze.txt
docker run --rm -v /tmp/pyfreeze.txt:/src/requirements.txt:ro aquasec/trivy:latest \
  fs /src --scanners vuln

# 4. the running site. Baseline scan, no login needed, crawls what it can reach
php -S 127.0.0.1:8767 -t public_html dev-router.php &
mkdir -p /tmp/zap && docker run --rm --network=host -v /tmp/zap:/zap/wrk:rw \
  zaproxy/zap-stable:latest zap-baseline.py -t http://127.0.0.1:8767 -r report.html
```

On Docker Desktop, swap `--network=host` for `-t http://host.docker.internal:8767`. Set
`APP_DEBUG=0` in `.env` before scanning, or ZAP reports the debug flag on its own.

Found something we missed? Open an issue with the tool, the rule or alert name, and the URL.

## Who made it

Built and run for [mycivicnews.com](https://mycivicnews.com), then turned into a template
for anyone who wants the same thing in their own state or county.

**MIT licensed.** Fork it, rename it, sell sponsorships, cover your own county.

---

Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
