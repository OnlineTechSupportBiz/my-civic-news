#!/usr/bin/env python3
# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Install the pipeline crontab for this checkout.

    python3 tools/install_cron.py            # install / update the block
    python3 tools/install_cron.py --print    # show the result, change nothing
    python3 tools/install_cron.py --remove   # take the block back out

cron/crontab.txt is a template: this script replaces `@PROJECT@` with the absolute path of
this repository and swaps the marked block. Any crontab lines outside the markers are
kept, so it is safe to run on a host that already has jobs.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "cron" / "crontab.txt"
BEGIN = "# >>> local-news-pipeline (managed by tools/install_cron.py) >>>"
END = "# <<< local-news-pipeline <<<"


def current_crontab() -> str:
    proc = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    return proc.stdout if proc.returncode == 0 else ""


def block() -> str:
    lines = TEMPLATE.read_text(encoding="utf-8").splitlines()
    lines = [l if l.startswith("#") else l.replace("@PROJECT@", str(ROOT)) for l in lines]
    start = next(i for i, l in enumerate(lines) if l.startswith(BEGIN))
    stop = next(i for i, l in enumerate(lines) if l.startswith(END))
    return "\n".join(lines[start:stop + 1])


def strip_old(existing: str) -> str:
    if BEGIN not in existing:
        # a pre-marker crontab that only holds this project's jobs is replaced wholesale
        entries = [l for l in existing.splitlines() if l.strip() and not l.lstrip().startswith("#")]
        if entries and all(str(ROOT / "cron") in line for line in entries):
            return ""
    kept, inside = [], False
    for line in existing.splitlines():
        if line.startswith(BEGIN):
            inside = True
            continue
        if line.startswith(END):
            inside = False
            continue
        if inside:
            continue
        # an older install had no markers: drop its own entry lines, keep everything else
        if not line.lstrip().startswith("#") and str(ROOT / "cron") in line:
            continue
        kept.append(line)
    return "\n".join(kept).strip("\n")


def main(argv: list[str]) -> int:
    args = set(argv[1:])
    merged = strip_old(current_crontab())
    if "--remove" not in args:
        merged = (merged + "\n\n" if merged else "") + block()
    merged = merged.strip("\n") + "\n"

    if "--print" in args:
        print(merged)
        return 0
    proc = subprocess.run(["crontab", "-"], input=merged, text=True)
    if proc.returncode != 0:
        print("crontab refused the file", file=sys.stderr)
        return 1
    print(merged)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
