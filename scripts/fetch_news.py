"""
fetch_news.py

Enrich episodes.json with a "news" panel for each episode - a representative
headline from The New York Times on the day the episode first aired.

How it works:
- NYT's Archive API returns every article for a given month, not a specific
  day. So we group episodes by (year, month), fetch each unique month once,
  cache the raw response under data/raw/, then pick a headline per episode
  from the cached month.
- We prefer front-page news (print_section == "A" + type_of_material ==
  "News"), falling back to any news article on that date.

Per NYT terms, we only store and display the headline, abstract, byline,
publication date, and a URL linking back to NYT. We do not store article
bodies.

Usage (from the project root):
    python scripts\fetch_news.py
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EPISODES_PATH = PROJECT_ROOT / "docs" / "data" / "episodes.json"
CACHE_DIR = PROJECT_ROOT / "data" / "raw"
NYT_ARCHIVE_URL = "https://api.nytimes.com/svc/archive/v1/{year}/{month}.json"
# NYT Archive API limit: 5 requests per minute, 500 per day.
# 13s gap keeps us comfortably under 5/min (4.6/min) with room for jitter.
REQUEST_GAP_SECONDS = 13.0
# On HTTP 429 we retry this many times with exponential backoff, honoring
# the Retry-After header when the server sends one.
MAX_429_RETRIES = 5


def load_api_key() -> str:
    load_dotenv(PROJECT_ROOT / ".env")
    key = os.environ.get("NYT_API_KEY", "").strip()
    if not key:
        sys.exit(
            "NYT_API_KEY is missing. Add it to .env in the project root. "
            "Get one at https://developer.nytimes.com/"
        )
    return key


def load_episodes() -> dict:
    if not EPISODES_PATH.exists():
        sys.exit(f"{EPISODES_PATH} not found - run fetch_episodes.py first.")
    return json.loads(EPISODES_PATH.read_text(encoding="utf-8"))


def save_episodes(payload: dict) -> None:
    # Atomic write: serialize fully in memory first, then write to a temp file
    # and os.replace it over the real one. If anything goes wrong mid-run we
    # still have the previous episodes.json intact (and a .bak snapshot).
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    tmp_path = EPISODES_PATH.with_suffix(".json.tmp")
    tmp_path.write_text(text, encoding="utf-8")
    if EPISODES_PATH.exists():
        shutil.copy2(EPISODES_PATH, EPISODES_PATH.with_suffix(".json.bak"))
    os.replace(tmp_path, EPISODES_PATH)


def iter_episodes(payload: dict):
    for season in payload.get("seasons", []):
        for ep in season.get("episodes", []):
            yield season.get("season"), ep


def unique_year_months(payload: dict) -> list[tuple[int, int]]:
    ym: set[tuple[int, int]] = set()
    for _, ep in iter_episodes(payload):
        d = ep.get("air_date") or ""
        if len(d) >= 7 and d[4] == "-":
            try:
                ym.add((int(d[0:4]), int(d[5:7])))
            except ValueError:
                continue
    return sorted(ym)


def cache_path(year: int, month: int) -> Path:
    return CACHE_DIR / f"nyt_{year:04d}_{month:02d}.json"


def fetch_month(year: int, month: int, api_key: str) -> dict:
    """Fetch one month of NYT articles, using a local cache if available."""
    path = cache_path(year, month)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    url = NYT_ARCHIVE_URL.format(year=year, month=month)
    print(f"  Fetching NYT {year:04d}-{month:02d}...")

    # NYT Archive limits to 5 req/min. On 429 we honor Retry-After if
    # present, otherwise do exponential backoff (30s, 60s, 120s, ...) up
    # to MAX_429_RETRIES attempts before giving up.
    backoff = 30
    for attempt in range(MAX_429_RETRIES + 1):
        resp = requests.get(url, params={"api-key": api_key}, timeout=30)
        if resp.status_code != 429:
            break
        if attempt == MAX_429_RETRIES:
            break
        retry_after = resp.headers.get("Retry-After")
        wait = None
        if retry_after:
            try:
                wait = int(retry_after)
            except ValueError:
                wait = None
        if wait is None:
            wait = backoff
            backoff *= 2
        print(f"  Rate limited (429). Sleeping {wait}s before retry {attempt + 1}/{MAX_429_RETRIES}...")
        time.sleep(wait)

    resp.raise_for_status()
    data = resp.json()
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    time.sleep(REQUEST_GAP_SECONDS)
    return data


def pick_headline(month_payload: dict, air_date: str) -> dict | None:
    """Return a representative article for the given air_date, or None."""
    docs = (month_payload.get("response") or {}).get("docs") or []
    same_day = [d for d in docs if (d.get("pub_date") or "").startswith(air_date)]
    if not same_day:
        return None

    def score(doc: dict) -> tuple:
        type_of_material = (doc.get("type_of_material") or "").lower()
        print_section = (doc.get("print_section") or "").upper()
        news_desk = (doc.get("news_desk") or "").lower()
        # Lower is better for sorting: prefer News, Front Page section A,
        # then straight news desks, then earlier print pages.
        try:
            page = int(str(doc.get("print_page") or "9999"))
        except ValueError:
            page = 9999
        return (
            0 if type_of_material == "news" else 1,
            0 if print_section == "A" else 1,
            0 if news_desk in {"foreign", "national", "washington", "metro"} else 1,
            page,
        )

    best = sorted(same_day, key=score)[0]
    headline = (best.get("headline") or {}).get("main") or ""
    byline = (best.get("byline") or {}).get("original") or ""
    return {
        "headline": headline.strip(),
        "abstract": (best.get("abstract") or best.get("snippet") or "").strip(),
        "byline": byline.strip(),
        "pub_date": (best.get("pub_date") or "")[:10],
        "url": best.get("web_url") or "",
        "news_desk": best.get("news_desk") or "",
        "print_section": best.get("print_section") or "",
    }


def ensure_sources(payload: dict) -> None:
    payload.setdefault("sources", {})
    payload["sources"]["news"] = {
        "name": "The New York Times",
        "api": "Archive API",
        "url": "https://developer.nytimes.com/docs/archive-product/1/overview",
        "attribution": (
            "Headlines from The New York Times, fetched via the NYT Archive API. "
            "Click through to read the full article on nytimes.com."
        ),
        "terms_url": "https://developer.nytimes.com/terms",
        "fetched_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }


def main() -> int:
    api_key = load_api_key()
    payload = load_episodes()

    # Group episodes by year-month so we fetch each month only once.
    months = unique_year_months(payload)
    print(f"Will fetch {len(months)} unique NYT months for the show's run.")

    month_cache: dict[tuple[int, int], dict] = {}
    for year, month in months:
        month_cache[(year, month)] = fetch_month(year, month, api_key)

    ensure_sources(payload)

    matched = 0
    missing = 0
    for _, ep in iter_episodes(payload):
        air_date = ep.get("air_date") or ""
        if len(air_date) < 7:
            continue
        year, month = int(air_date[0:4]), int(air_date[5:7])
        data = month_cache.get((year, month))
        if not data:
            continue
        article = pick_headline(data, air_date)
        if article:
            ep["news"] = article
            matched += 1
        else:
            ep["news"] = None
            missing += 1

    save_episodes(payload)
    print(f"Done. Matched headlines for {matched} episodes; {missing} had no article on that exact date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
