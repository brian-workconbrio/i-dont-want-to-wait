"""
refresh_all.py

One-command refresh of every data source behind the site.

Runs in order:
  1. fetch_episodes.py   - pull episode data from Wikipedia
  2. fetch_news.py       - enrich with NYT Archive headlines
  3. fetch_images.py     - enrich with Smithsonian Open Access images

Any step can be skipped via flags:
    python scripts\refresh_all.py --skip-news --skip-images

Usage (from project root):
    python scripts\refresh_all.py
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
STEPS = [
    ("episodes", "fetch_episodes.py", "--skip-episodes"),
    ("news", "fetch_news.py", "--skip-news"),
    ("images", "fetch_images.py", "--skip-images"),
]


def run(script_name: str) -> int:
    """Run one of the sibling scripts using the current Python interpreter."""
    path = SCRIPTS_DIR / script_name
    print(f"\n=== {script_name} ===")
    result = subprocess.run([sys.executable, str(path)])
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for _, _, flag in STEPS:
        parser.add_argument(flag, action="store_true")
    args = parser.parse_args()

    for label, script, flag in STEPS:
        flag_name = flag.lstrip("-").replace("-", "_")
        if getattr(args, flag_name, False):
            print(f"Skipping {label} step (flag {flag}).")
            continue
        code = run(script)
        if code != 0:
            print(f"\n{script} exited with code {code}. Aborting.")
            return code

    print("\nAll requested steps completed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
