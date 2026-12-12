# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Shared bootstrap for the cron entry points.

Each `cron_<interval>.py` at the project root calls `main("<interval>")` from here. This
module does three things, in order, every run:

1. **Venv.** If the interpreter running it is not the project virtualenv, it creates
   `.venv` when missing and re-executes itself with `.venv/bin/python`. Nothing is ever
   installed into the host's system Python.
2. **Dependencies.** Installs `requirements.txt` into that venv with pip, hash stamped so
   the install only repeats when the requirements file changes. `INSTALL_BROWSERS=1` also
   runs `playwright install chromium`, which the three scrapling adapters need.
3. **Pipeline.** Runs `local_news.cli run` once per city in the interval's list from
   `config/intervals.yaml`, with `--days <lookback_days>`. Each city is its own process
   step, so one bad portal cannot take the batch down; a lock file stops two cron ticks
   overlapping, one *batch* lock makes a whole interval wait for the interval before it
   to finish, and everything is appended to `logs/cron-<interval>.log`.

Settings come from `.env` in the project root: `DATABASE_URL`, `LLM_BASE_URL`,
`LLM_API_KEY`, `LLM_MODEL`, `REDIS_URL` and the rest. `.env` is loaded before anything
else and the real environment wins over it, so a stray export in the crontab would shadow
`.env` -- keep the crontab free of pipeline settings.

Manual run:

    .venv/bin/python cron_2_day.py            # normal
    CRON_DRY_RUN=1 cron_2_day.py              # list the cities and stop
    CRON_ONLY_CITIES=phoenix,mesa cron_2_day.py
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"
VENV_PY = VENV / "bin" / "python"
REQUIREMENTS = ROOT / "requirements.txt"
STAMP = VENV / ".requirements.sha256"
INTERVALS = ROOT / "config" / "intervals.yaml"
LOGS = ROOT / "logs"
MIN_PYTHON = (3, 11)


def log(interval: str, message: str) -> None:
    LOGS.mkdir(exist_ok=True)
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}"
    print(line, flush=True)
    with (LOGS / f"cron-{interval}.log").open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def load_dotenv() -> None:
    """Read .env without overriding anything already in the environment."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def ensure_venv(interval: str) -> None:
    if sys.prefix == str(VENV):
        return
    if sys.version_info < MIN_PYTHON:
        raise SystemExit(
            f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ required, this is {sys.version.split()[0]}. "
            "Point the cron job at a newer python3 binary."
        )
    if not VENV_PY.exists():
        log(interval, f"creating virtualenv at {VENV}")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    log(interval, f"re-executing under {VENV_PY}")
    os.execv(str(VENV_PY), [str(VENV_PY), str(Path(sys.argv[0]).resolve()), *sys.argv[1:]])


def package_importable() -> bool:
    """True when the venv can actually import the project.

    The editable install writes an absolute path into a `.pth`, so a venv that was copied
    along with the project, rebuilt, or left half installed can still match the hash stamp
    while `local_news` no longer imports. The stamp alone is not proof the venv works.
    """
    if not VENV_PY.exists():
        return False
    proc = subprocess.run(
        [str(VENV_PY), "-c", "import local_news.cli"],
        cwd="/",
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0


def ensure_dependencies(interval: str) -> None:
    global STAMP
    if not REQUIREMENTS.exists():
        log(interval, "requirements.txt missing, keeping whatever the venv has")
        return
    digest = hashlib.sha256(REQUIREMENTS.read_bytes())
    for extra in (ROOT / "pyproject.toml", ROOT / "requirements-ocr.txt", ROOT / "requirements-browser.txt"):
        if extra.exists():
            digest.update(extra.read_bytes())
    wanted = digest.hexdigest()
    if (
        STAMP.exists()
        and STAMP.read_text(encoding="utf-8").strip() == wanted
        and package_importable()
    ):
        return
    if STAMP.exists() and STAMP.read_text(encoding="utf-8").strip() == wanted:
        log(interval, "venv cannot import local_news, reinstalling")
    log(interval, "installing requirements.txt into the venv")
    subprocess.run(
        [str(VENV_PY), "-m", "pip", "install", "--upgrade", "pip", "--quiet"],
        check=False,
    )
    subprocess.run(
        [str(VENV_PY), "-m", "pip", "install", "-r", str(REQUIREMENTS), "--quiet"],
        check=True,
    )
    # editable install of this project, so `python -m local_news.cli` resolves
    subprocess.run(
        [str(VENV_PY), "-m", "pip", "install", "-e", str(ROOT), "--quiet"], check=True
    )
    # OCR is optional: onnxruntime lags new CPython releases, so a missing wheel means this
    # host runs without OCR instead of failing the whole install
    ocr_reqs = ROOT / "requirements-ocr.txt"
    if ocr_reqs.exists() and os.environ.get("SKIP_OCR") != "1":
        log(interval, "installing requirements-ocr.txt (optional)")
        ocr = subprocess.run(
            [str(VENV_PY), "-m", "pip", "install", "-r", str(ocr_reqs), "--quiet"],
            capture_output=True, text=True,
        )
        if ocr.returncode != 0:
            tail = (ocr.stderr or "").strip().splitlines()[-1:]
            log(interval, "OCR packages unavailable here, running without OCR"
                + (f": {tail[0]}" if tail else ""))

    browser_reqs = ROOT / "requirements-browser.txt"
    if browser_reqs.exists() and os.environ.get("INSTALL_BROWSERS") == "1":
        log(interval, "installing requirements-browser.txt and chromium")
        subprocess.run(
            [str(VENV_PY), "-m", "pip", "install", "-r", str(browser_reqs), "--quiet"],
            check=False,
        )
        subprocess.run(
            [str(VENV_PY), "-m", "playwright", "install", "chromium"], check=False
        )
    STAMP.write_text(wanted, encoding="utf-8")


def read_interval(interval: str) -> tuple[list[str], int]:
    import yaml

    data = yaml.safe_load(INTERVALS.read_text(encoding="utf-8")) or {}
    block = (data.get("intervals") or {}).get(interval)
    if not block:
        raise SystemExit(f"{INTERVALS} has no '{interval}' section")
    cities = list(block.get("cities") or [])
    lookback = int(block.get("lookback_days") or 3)
    only = [c.strip() for c in os.environ.get("CRON_ONLY_CITIES", "").split(",") if c.strip()]
    if only:
        cities = [c for c in cities if c in only]
    return cities, lookback


def lock_file(interval: str):
    import fcntl

    LOGS.mkdir(exist_ok=True)
    handle = (LOGS / f".cron-{interval}.lock").open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log(interval, "previous run still going, skipping this tick")
        return None
    return handle


def batch_lock(interval: str):
    """One interval at a time across the whole box.

    The crontab starts the five intervals an hour apart, and the weekly and biweekly
    batches run for hours, so their starts would otherwise overlap. This lock is blocking:
    a tick that finds another interval running waits its turn and logs once while it does,
    so the staggering spaces the starts without ever scraping two batches at once. Give up
    after CRON_BATCH_WAIT seconds (default 12h) instead of queueing forever behind a hung
    batch.
    """
    import fcntl

    LOGS.mkdir(exist_ok=True)
    handle = (LOGS / ".cron-batch.lock").open("w")
    deadline = time.monotonic() + float(os.environ.get("CRON_BATCH_WAIT", 12 * 3600))
    waiting = False
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            if time.monotonic() >= deadline:
                handle.close()
                log(interval, "another interval never finished, skipping this tick")
                return None
            if not waiting:
                log(interval, "another interval is running, waiting for it to finish")
                waiting = True
            time.sleep(60)
            continue
        handle.seek(0)
        handle.truncate()
        handle.write(f"{interval} {datetime.now():%Y-%m-%d %H:%M:%S}\n")
        handle.flush()
        return handle


def run_city(interval: str, slug: str, lookback: int) -> tuple[bool, str]:
    started = time.monotonic()
    cmd = [
        str(VENV_PY),
        "-m",
        "local_news.cli",
        "run",
        "--city",
        slug,
        "--days",
        str(lookback),
    ]
    log(interval, f"start {slug} (lookback {lookback}d)")
    proc = subprocess.run(
        cmd, cwd=str(ROOT), capture_output=True, text=True, env=os.environ.copy()
    )
    elapsed = time.monotonic() - started
    tail = [l.strip() for l in (proc.stdout or "").splitlines() if l.strip()]
    # the per-city summary line looks like "<slug>: articles=N ... error=-"; prefer it over
    # trailing noise such as "For more information check: https://... 403"
    summary = next((l for l in reversed(tail) if re.match(r"^\S+:\s", l)), tail[-1] if tail else "")
    if proc.returncode != 0:
        # last meaningful stderr line: the "(Background on this error at: ...)" hint
        # SQLAlchemy appends is useless, so prefer the exception line above it
        err = [l.strip() for l in (proc.stderr or "").splitlines() if l.strip()]
        err = [l for l in err if not l.startswith("(Background on this error")]
        summary = summary or (
            next((l for l in reversed(err) if re.search(r"(Error|Exception)\)?:", l)), None)
            or (err[-1] if err else f"exit {proc.returncode}")
        )
        log(interval, f"FAIL {slug} after {elapsed:.0f}s: {summary}")
        return False, summary
    log(interval, f"done {slug} in {elapsed:.0f}s: {summary}")
    return True, summary


def main(interval: str) -> int:
    load_dotenv()
    ensure_venv(interval)
    ensure_dependencies(interval)
    cities, lookback = read_interval(interval)
    if not cities:
        log(interval, "no cities configured, nothing to do")
        return 0
    if os.environ.get("CRON_DRY_RUN") == "1":
        log(interval, f"dry run: {len(cities)} cities, lookback {lookback}d: {', '.join(cities)}")
        return 0

    handle = lock_file(interval)
    if handle is None:
        return 0
    batch = batch_lock(interval)
    if batch is None:
        return 0
    log(interval, f"run begins: {len(cities)} cities, lookback {lookback}d")
    failures: list[str] = []
    for slug in cities:
        ok, _summary = run_city(interval, slug, lookback)
        if not ok:
            failures.append(slug)
    log(
        interval,
        f"run complete: {len(cities) - len(failures)} ok, {len(failures)} failed"
        + (f" ({', '.join(failures)})" if failures else ""),
    )
    return 0 if not failures else 1
