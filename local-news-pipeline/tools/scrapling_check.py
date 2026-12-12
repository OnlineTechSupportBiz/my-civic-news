# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Answer one question on this host: does scrapling work at all?

    .venv/bin/python tools/scrapling_check.py

Three tiers, each reported independently, so a failure says which part of scrapling is
usable and which is not:

  1. package    import, version, which drivers are present
  2. http       scrapling's curl_cffi based Fetcher, no browser involved
  3. browser    StealthyFetcher, which starts Chromium through patchright

Tier 3 is the one the three JavaScript city sites need. Tiers 1 and 2 working with tier 3
failing means scrapling's HTTP side is fine and only its browser engine is unusable, which
is enough for every city that does not need a rendered page.
"""
from __future__ import annotations

import sys
import time
import traceback

TIMEOUT = 45
TARGETS = ("https://example.com", "https://www.stjohnsaz.gov/page/meetings-agendas")


def timed(label: str, fn) -> tuple[bool, str]:
    started = time.perf_counter()
    try:
        detail = fn()
        return True, f"{label}: ok in {time.perf_counter() - started:.1f}s  {detail}"
    except Exception as exc:  # noqa: BLE001
        first = str(exc).strip().splitlines()
        return False, f"{label}: FAIL in {time.perf_counter() - started:.1f}s  {type(exc).__name__}: {first[0][:160] if first else ''}"


def tier_import() -> tuple[bool, str]:
    def check() -> str:
        import scrapling
        from scrapling.fetchers import Fetcher, StealthyFetcher  # noqa: F401

        return f"scrapling {scrapling.__version__}"

    ok, line = timed("package", check)
    return ok, line


def tier_http(url: str) -> tuple[bool, str]:
    def check() -> str:
        from scrapling.fetchers import Fetcher

        page = Fetcher.get(url, timeout=TIMEOUT, stealthy_headers=True)
        return f"{page.status} {len(page.body)} bytes"

    return timed(f"http {url}", check)


def tier_browser(url: str) -> tuple[bool, str]:
    def check() -> str:
        from scrapling.fetchers import StealthyFetcher

        page = StealthyFetcher.fetch(url, headless=True, network_idle=True, timeout=TIMEOUT * 1000)
        return f"{page.status} {len(page.body)} bytes"

    return timed(f"browser {url}", check)


def main() -> int:
    results: list[tuple[bool, str]] = []

    for fn in (tier_import,):
        results.append(fn())
    for url in TARGETS[:1]:
        results.append(tier_http(url))
    for url in TARGETS:
        results.append(tier_browser(url))

    print()
    for ok, line in results:
        print(("PASS  " if ok else "FAIL  ") + line)

    http_ok = results[1][0]
    browser_ok = any(r[0] for r in results[2:])
    print()
    if browser_ok:
        print("verdict: scrapling works fully on this host, browser included")
    elif http_ok:
        print("verdict: scrapling HTTP works, its browser engine does not;")
        print("         cities that need a rendered page cannot run here")
    else:
        print("verdict: scrapling is not usable on this host")

    if not browser_ok:
        print("\nfirst browser traceback, for reference:")
        try:
            from scrapling.fetchers import StealthyFetcher

            StealthyFetcher.fetch(TARGETS[0], headless=True, network_idle=True, timeout=TIMEOUT * 1000)
        except Exception:  # noqa: BLE001
            traceback.print_exc(limit=3)

    return 0 if browser_ok else 1


if __name__ == "__main__":
    sys.exit(main())
