# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Work out why Chromium will not start on this host, and print the fix.

    .venv/bin/python tools/browser_doctor.py

Shared hosts ship without the desktop libraries Chromium links against, and `playwright
install chromium` still "succeeds": it only downloads the browser. The unsupported-OS
warning ("downloading fallback build for ubuntu24.04-x64") is cosmetic.

For each browser the pipeline can use (patchright for scrapling, playwright for the plain
driver) this prints the executable path, the libraries `ldd` cannot resolve, the conda-forge
package that provides each, and then tries a real launch.
"""
from __future__ import annotations

import subprocess
import sys

# soname fragment -> conda-forge package that provides it
PROVIDERS = {
    "libnss3": "nss",
    "libnssutil3": "nss",
    "libnspr4": "nspr",
    "libsmime3": "nss",
    "libcups": "libcups",
    "libatk-1.0": "atk-1.0",
    "libatk-bridge": "at-spi2-atk",
    "libatspi": "at-spi2-core",
    "libdbus-1": "dbus",
    "libXcomposite": "xorg-libxcomposite",
    "libXdamage": "xorg-libxdamage",
    "libXrandr": "xorg-libxrandr",
    "libXfixes": "xorg-libxfixes",
    "libXext": "xorg-libxext",
    "libX11": "xorg-libx11",
    "libXrender": "xorg-libxrender",
    "libXcursor": "xorg-libxcursor",
    "libXi": "xorg-libxi",
    "libXtst": "xorg-libxtst",
    "libxcb": "libxcb",
    "libgbm": "libgbm",
    "libdrm": "libdrm",
    "libxkbcommon": "libxkbcommon",
    "libasound": "alsa-lib",
    "libexpat": "expat",
    "libuuid": "libuuid",
    "libfontconfig": "fontconfig",
    "libfreetype": "freetype",
    "libpango": "pango",
    "libcairo": "cairo",
    "libglib-2.0": "glib",
    "libgobject-2.0": "glib",
}


def executable(driver: str) -> str | None:
    try:
        if driver == "patchright":
            from patchright.sync_api import sync_playwright
        else:
            from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            path = p.chromium.executable_path
            return path if path else None
    except Exception as exc:  # noqa: BLE001
        print(f"{driver:<11} driver problem: {type(exc).__name__}: {str(exc).splitlines()[0]}")
        return None


def missing_libs(binary: str) -> list[str]:
    try:
        out = subprocess.run(["ldd", binary], capture_output=True, text=True, timeout=60).stdout
    except Exception:  # noqa: BLE001
        return []
    return sorted({line.split("=>")[0].strip() for line in out.splitlines() if "not found" in line})


def try_launch(driver: str) -> str:
    try:
        if driver == "patchright":
            from patchright.sync_api import sync_playwright
        else:
            from playwright.sync_api import sync_playwright
        args = ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"]
        with sync_playwright() as p:
            # headless uses the separate headless shell; the full browser is a valid fallback
            last: Exception | None = None
            for headless in (True, False):
                try:
                    browser = p.chromium.launch(headless=headless, args=args)
                    version = browser.version
                    browser.close()
                    mode = "headless" if headless else "headed fallback"
                    return f"launch ok ({mode}), version {version}"
                except Exception as exc:  # noqa: BLE001
                    last = exc
            raise last if last else RuntimeError("no launch attempt")
    except Exception as exc:  # noqa: BLE001
        first = str(exc).strip().splitlines()
        return f"launch FAILED: {first[0] if first else type(exc).__name__}"


def install_hint(packages: list[str]) -> None:
    joined = " ".join(packages)
    print("\nInstall the missing libraries without root, either manager:")
    print("  # micromamba (about 10 MB)")
    print("  cd ~ && curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj bin/micromamba")
    print(f"  ~/bin/micromamba create -y -p ~/libs -c conda-forge {joined}")
    print("  # or miniconda")
    print("  cd ~ && curl -Ls https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh -o mc.sh")
    print("  bash mc.sh -b -p ~/miniconda3")
    print(f"  ~/miniconda3/bin/conda create -y -p ~/libs -c conda-forge --override-channels {joined}")
    print("  export LD_LIBRARY_PATH=$HOME/libs/lib:$LD_LIBRARY_PATH   # also put this in the crontab")
    print("  .venv/bin/python tools/browser_doctor.py                 # re-run to confirm")


def main() -> int:
    needed: set[str] = set()
    results: dict[str, bool] = {}
    for driver in ("patchright", "playwright"):
        binary = executable(driver)
        if not binary:
            results[driver] = False
            continue
        print(f"\n{driver}")
        print(f"  browser   {binary}")
        missing = missing_libs(binary)
        if missing:
            print("  missing   " + ", ".join(missing))
            for lib in missing:
                package = next((p for frag, p in PROVIDERS.items() if frag in lib), None)
                print(f"            {lib:<24} -> {package or 'no mapping, search conda-forge'}")
                if package:
                    needed.add(package)
        else:
            print("  missing   none")
        launch = try_launch(driver)
        results[driver] = launch.startswith("launch ok")
        print(f"  {launch}")

    # scrapling drives patchright, so that is the one the pipeline really needs
    healthy = results.get("patchright", False)

    if needed:
        install_hint(sorted(needed))

    if healthy and not results.get("playwright", False):
        print("\nThe pipeline drives patchright, so a playwright-only miss is harmless;")
        print("run `.venv/bin/python -m playwright install chromium` if you want both.")

    print("\nbrowsers usable" if healthy else "\nbrowsers NOT usable on this host yet")
    return 0 if healthy else 1


if __name__ == "__main__":
    sys.exit(main())
