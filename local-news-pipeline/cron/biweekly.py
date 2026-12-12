#!/usr/bin/env python3
# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Twice a month cities: the biweekly bucket from config/intervals.yaml.

    15 8 */2 * *   /usr/bin/python3 /path/to/pipeline/cron/biweekly.py

Run it with any python3 3.11 or newer, including a uv managed one; it rebuilds .venv with
that interpreter when needed, installs the requirements, then runs the pipeline once per
city. Safe from a crontab as is.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main("biweekly"))
