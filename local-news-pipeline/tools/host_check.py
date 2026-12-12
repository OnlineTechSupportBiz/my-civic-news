# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Report what this host can and cannot run, before you trust a cron tick to it.

    python3 tools/host_check.py          # plain python3 is fine, it reports what is missing

Checks, in order: interpreter version, glibc, the wheel packages the pipeline imports,
the OCR tier, the browser tier the three JS-challenge cities need, and whether the database
cache tables answer. Exit code is 0 when the core tier works, 1 when it does not, so you can
run it from cron once after uploading.
"""
from __future__ import annotations

import importlib
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

TIERS = {
    "core": [
        ("sqlalchemy", "database access"),
        ("pymysql", "MariaDB driver"),
        ("pydantic", "schemas"),
        ("pydantic_settings", "settings"),
        ("yaml", "city + interval config"),
        ("httpx", "plain HTTP fetches"),
        ("pymupdf", "PyMuPDF, PDF text"),
        ("textstat", "readability grade"),
        ("mmh3", "source hashing"),
        ("docx", "Word attachments"),
        ("pptx", "PowerPoint attachments"),
        ("olefile", "legacy .doc attachments"),
        ("curl_cffi", "Cloudflare impersonation"),
        ("redis", "optional fast cache"),
    ],
    "ocr": [
        ("numpy", "arrays for OCR"),
        ("onnxruntime", "OCR inference"),
        ("cv2", "image handling for OCR"),
        ("rapidocr_onnxruntime", "scanned packets"),
    ],
    "browser": [
        ("scrapling", "JS-challenge portals"),
        ("playwright", "Chromium driver"),
    ],
}


def check_tier(name: str) -> tuple[bool, list[str]]:
    missing: list[str] = []
    for module, why in TIERS[name]:
        try:
            importlib.import_module(module)
        except Exception as exc:  # noqa: BLE001 - report, never crash the check
            missing.append(f"{module} ({why}): {type(exc).__name__}")
    return not missing, missing


def ldd_missing(binary: str) -> list[str]:
    """Shared libraries the browser binary wants and the loader cannot find."""
    try:
        out = subprocess.run(["ldd", binary], capture_output=True, text=True, timeout=30).stdout
    except Exception:  # noqa: BLE001
        return []
    return sorted({line.split("=>")[0].strip() for line in out.splitlines() if "not found" in line})


def check_browser_launch() -> tuple[bool, str]:
    """Actually start Chromium. Module presence is not the same as a working browser."""
    try:
        from patchright.sync_api import sync_playwright
    except Exception:  # noqa: BLE001
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:  # noqa: BLE001
            return False, f"no playwright or patchright driver: {type(exc).__name__}"
    args = ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"]
    try:
        with sync_playwright() as p:
            binary = p.chromium.executable_path
            if not binary or not Path(binary).exists():
                return False, "browser not downloaded (run: .venv/bin/python -m patchright install chromium)"
            browser = p.chromium.launch(args=args)
            version = browser.version
            browser.close()
            return True, f"{version} ({binary})"
    except Exception as exc:  # noqa: BLE001
        missing = ldd_missing(binary)
        detail = f"; missing libs: {', '.join(missing)}" if missing else ""
        return False, f"{type(exc).__name__}: {str(exc).splitlines()[0]}{detail}"


def main() -> int:
    ok = True
    version = ".".join(str(p) for p in sys.version_info[:3])
    good_version = sys.version_info >= (3, 11)
    print(f"python            {version} {'ok' if good_version else 'NEEDS 3.11+'}  ({sys.executable})")
    ok = ok and good_version

    try:
        glibc = platform.libc_ver()[1] or "unknown"
    except Exception:  # noqa: BLE001
        glibc = "unknown"
    print(f"glibc             {glibc} (wheels want 2.17+)")
    print(f"machine           {platform.machine()}")
    print(f"disk free here    {shutil.disk_usage('.').free // (1024 * 1024)} MB")

    for tier in ("core", "ocr", "browser"):
        passed, missing = check_tier(tier)
        print(f"{tier:<17} {'ok' if passed else 'INCOMPLETE'}")
        for line in missing:
            print(f"                  missing {line}")
        if tier == "core":
            ok = ok and passed

    libs = os.environ.get("LD_LIBRARY_PATH") or ""
    print(f"LD_LIBRARY_PATH   {libs or 'unset (a shared host usually needs its own lib dir here)'}")

    browser_ok, detail = check_browser_launch()
    print(f"browser launch    {'ok' if browser_ok else 'FAILED'} {detail}")

    try:
        from local_news.pipeline.redis_store import get_redis

        cache = get_redis()
        cache.set("host_check", "1", ex=30)
        answered = cache.get("host_check") == "1"
        cache.delete("host_check")
        print(f"cache backend     {type(cache).__name__} {'ok' if answered else 'wrote but did not read back'}")
        ok = ok and answered
    except Exception as exc:  # noqa: BLE001
        print(f"cache backend     FAILED {type(exc).__name__}: {exc}")
        ok = False

    print("\ncore tier works" if ok else "\ncore tier is NOT usable on this host", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
