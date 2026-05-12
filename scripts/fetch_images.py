"""
fetch_images.py

Enrich episodes.json with a public-domain image for each episode, sourced
from the Smithsonian Open Access collection.

Approach (v2 - title-seeded):
- The episode title is what the user actually sees on each card, so we seed
  the image search from the title rather than the synopsis. We pick the
  longest substantive word in the title (skipping articles and Dawson's
  Creek character names).
- For each seed keyword we run a tiered Smithsonian query, narrowest and
  most visually rich first, and stop at the first hit:
    1. art-prefix ("painting"/"photograph"/"watercolor") + keyword,
       restricted to art-focused Smithsonian units (SAAM, NPG, CHNDM, ...).
    2. just the keyword, same art-focused units.
    3. just the keyword, no unit restriction (matches anything with an
       image).
- If the title's keyword yields nothing, we fall back through a themed
  pool of coastal / New England / Americana terms.
- All Smithsonian Open Access content is CC0 / public domain. Images may
  be reused across episodes; uniqueness is not enforced.

Diagnostics:
- Prints an end-of-run summary: overall match rate, breakdown by outcome
  (matched_title / matched_fallback / no_match), and per-season match
  rate.
- Writes a detailed per-episode log to data/image_fetch_log.json so the
  user can QA which titles missed and why.

Usage (from the project root):
    python scripts\\fetch_images.py
"""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EPISODES_PATH = PROJECT_ROOT / "docs" / "data" / "episodes.json"
LOG_PATH = PROJECT_ROOT / "data" / "image_fetch_log.json"
SEARCH_URL = "https://api.si.edu/openaccess/api/v1.0/search"
REQUEST_GAP_SECONDS = 0.5

# Titles are short, so this stopword list is small - just connective words
# that wouldn't make sense as image seeds.
TITLE_STOPWORDS = {
    "a", "an", "and", "as", "at", "be", "but", "by", "for", "from", "if",
    "in", "into", "is", "it", "its", "of", "on", "or", "so", "the", "to",
    "too", "with", "i", "me", "my", "you", "your", "yours", "he", "him",
    "his", "she", "her", "hers", "they", "them", "their", "we", "us",
    "our", "this", "that", "these", "those", "are", "was", "were", "do",
    "does", "did", "have", "has", "had", "part", "one", "two", "three",
    "first", "last", "next", "all", "any", "some",
}

# Dawson's Creek core characters and recurring names - strip these so we
# don't end up searching the Smithsonian for "Pacey" portraits.
CHARACTER_NAMES = {
    name.lower()
    for name in [
        "Dawson", "Joey", "Josephine", "Pacey", "Jen", "Jack", "Andie",
        "Dawson's", "Joey's", "Pacey's", "Jen's", "Jack's", "Andie's",
        "Mitch", "Gail", "Grams", "Evelyn", "Bessie", "Bodie", "Doug",
        "Abby", "Chris", "Tamara", "Audrey", "Eddie", "Eve", "Will",
        "Leery", "Potter", "Witter", "McPhee", "Lindley",
        "Capeside",
    ]
}

# Smithsonian unit codes that lean visually rich:
#   SAAM     - Smithsonian American Art Museum
#   NPG      - National Portrait Gallery
#   CHNDM    - Cooper Hewitt (design)
#   HMSG     - Hirshhorn Museum (modern art)
#   FSG      - Freer / Sackler (Asian art)
#   FSA      - Freer / Sackler archives
#   ACM      - National Museum of African Art
#   NMAAHC   - National Museum of African American History and Culture
#   AAA      - Archives of American Art
ART_UNIT_CODES = [
    "SAAM", "NPG", "CHNDM", "HMSG", "FSG", "FSA", "ACM", "NMAAHC", "AAA",
]

# Visual-impact prefixes tried as the first search tier per keyword.
ART_PREFIXES = ["painting", "photograph", "watercolor"]

# Themed fallback pool. Kept Smithsonian-friendly (nouns that art collections
# actually tag) and skewed toward the show's Cape-Cod-coastal vibe.
FALLBACK_KEYWORDS = [
    # Coastal / marine
    "harbor", "lighthouse", "schooner", "sailboat", "wharf", "pier",
    "seashore", "coast", "marsh", "estuary", "tidewater", "shore",
    "boathouse", "rowboat", "skiff", "buoy", "seagull", "fishing village",
    # Light / atmosphere
    "sunset", "moonlight", "twilight", "summer evening", "fog",
    # Setting
    "New England", "Cape Cod", "Massachusetts", "cottage",
    # Americana
    "diner", "porch", "rocking chair", "summer night", "marina",
    "wildflowers", "field", "screen door",
]


def load_api_key() -> str:
    load_dotenv(PROJECT_ROOT / ".env")
    key = os.environ.get("DATA_GOV_API_KEY", "").strip()
    if not key:
        sys.exit(
            "DATA_GOV_API_KEY is missing. Add it to .env in the project root. "
            "Get one at https://api.data.gov/signup/"
        )
    return key


def load_episodes() -> dict:
    if not EPISODES_PATH.exists():
        sys.exit(f"{EPISODES_PATH} not found - run fetch_episodes.py first.")
    return json.loads(EPISODES_PATH.read_text(encoding="utf-8"))


def save_episodes(payload: dict) -> None:
    # Atomic write: serialize fully in memory first, then write to a temp file
    # and os.replace it over the real one. Keeps a .bak of the previous run
    # so a mid-fetch interrupt can't truncate episodes.json.
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    tmp_path = EPISODES_PATH.with_suffix(".json.tmp")
    tmp_path.write_text(text, encoding="utf-8")
    if EPISODES_PATH.exists():
        shutil.copy2(EPISODES_PATH, EPISODES_PATH.with_suffix(".json.bak"))
    os.replace(tmp_path, EPISODES_PATH)


# ---------- Keyword extraction ----------

def pick_title_keyword(title: str) -> str:
    """Pick the most visually evocative substantive word from an episode
    title. Strips articles, common words, and character names. Prefer the
    longest remaining word; on a tie return the earlier one.
    """
    if not title:
        return ""
    # Allow letters, apostrophes, and hyphens inside a token.
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", title)
    candidates = []
    for w in words:
        if len(w) < 2:
            continue
        lw = w.lower()
        # Strip a possessive suffix only if it's an actual "'s" at the end.
        if lw.endswith("'s"):
            lw = lw[:-2]
        if lw in TITLE_STOPWORDS or lw in CHARACTER_NAMES:
            continue
        candidates.append(w)
    if not candidates:
        return ""
    candidates.sort(key=lambda w: (-len(w), words.index(w)))
    return candidates[0]


# ---------- Smithsonian queries ----------

# Module-level cache so repeated queries (e.g., same fallback shared across
# episodes) only hit the API once per run.
_QUERY_CACHE: dict[str, list[dict]] = {}


def _build_query(
    keyword: str,
    *,
    art_prefix: str = "",
    unit_codes: list[str] | None = None,
) -> str:
    parts = []
    if art_prefix:
        parts.append(f"({art_prefix} AND {keyword})")
    else:
        parts.append(keyword)
    parts.append("online_media_type:Images")
    if unit_codes:
        units = " OR ".join(f"unit_code:{u}" for u in unit_codes)
        parts.append(f"({units})")
    return " AND ".join(parts)


def _run_query(query: str, api_key: str) -> list[dict]:
    """Run a single Smithsonian search and return the raw rows. Cached."""
    if query in _QUERY_CACHE:
        return _QUERY_CACHE[query]
    params = {"api_key": api_key, "q": query, "rows": 10, "start": 0}
    try:
        resp = requests.get(SEARCH_URL, params=params, timeout=30)
    except requests.RequestException as e:
        print(f"    Smithsonian request failed: {e}")
        _QUERY_CACHE[query] = []
        return []
    if resp.status_code != 200:
        print(f"    Smithsonian returned {resp.status_code} for query {query!r}")
        _QUERY_CACHE[query] = []
        return []
    data = resp.json()
    rows = (data.get("response") or {}).get("rows") or []
    _QUERY_CACHE[query] = rows
    time.sleep(REQUEST_GAP_SECONDS)
    return rows


def _extract_image(row: dict) -> dict | None:
    content = row.get("content") or {}
    descriptive = content.get("descriptiveNonRepeating") or {}
    online_media = descriptive.get("online_media") or {}
    media_items = online_media.get("media") or []
    image_url = None
    for m in media_items:
        if (m.get("type") or "").lower() != "images":
            continue
        for r in (m.get("resources") or []):
            label = (r.get("label") or "").lower()
            if label in {"screen image", "high-resolution", "thumbnail image"}:
                image_url = r.get("url")
                if image_url:
                    break
        if not image_url and m.get("thumbnail"):
            image_url = m.get("thumbnail")
        if image_url:
            break
    if not image_url:
        return None
    title = (row.get("title") or "").strip()
    unit = descriptive.get("unit_code") or row.get("unitCode") or ""
    record_url = (descriptive.get("record_link") or "").strip()
    credit_line = ""
    freetext = (content.get("freetext") or {}).get("creditLine") or []
    if freetext:
        credit_line = (freetext[0].get("content") or "").strip()
    return {
        "title": title,
        "image_url": image_url,
        "source_url": record_url,
        "unit": unit,
        "credit": credit_line,
    }


def search_smithsonian(keyword: str, api_key: str) -> dict | None:
    """Try a tiered set of queries for one keyword, narrowest and most
    visually rich first. Return the first usable image or None.
    """
    strategies: list[dict] = []
    # Tier 1: art-prefix + art-focused units.
    for prefix in ART_PREFIXES:
        strategies.append({"art_prefix": prefix, "unit_codes": ART_UNIT_CODES})
    # Tier 2: art-focused units, no prefix.
    strategies.append({"art_prefix": "", "unit_codes": ART_UNIT_CODES})
    # Tier 3: anything with an image.
    strategies.append({"art_prefix": "", "unit_codes": None})

    for strat in strategies:
        query = _build_query(keyword, **strat)
        rows = _run_query(query, api_key)
        for row in rows:
            image = _extract_image(row)
            if image:
                return image
    return None


# ---------- Per-episode resolution ----------

def resolve_image(title: str, api_key: str) -> tuple[dict | None, dict]:
    """Pick a title keyword, run the tiered search, fall through to themed
    pool on misses. Returns (image_or_none, log_entry).
    """
    log: dict = {
        "title": title,
        "title_keyword": "",
        "seed_used": "",
        "seed_source": "",
        "outcome": "",
    }

    title_keyword = pick_title_keyword(title)
    log["title_keyword"] = title_keyword

    candidates: list[tuple[str, str]] = []
    if title_keyword:
        candidates.append(("title", title_keyword))
    fallbacks = FALLBACK_KEYWORDS.copy()
    random.shuffle(fallbacks)
    candidates.extend(("fallback", k) for k in fallbacks)

    for source, kw in candidates:
        result = search_smithsonian(kw, api_key)
        if result:
            result["keyword"] = kw
            result["keyword_source"] = source
            log["seed_used"] = kw
            log["seed_source"] = source
            log["outcome"] = "matched_title" if source == "title" else "matched_fallback"
            return result, log

    log["outcome"] = "no_match" if title_keyword else "no_keyword_and_no_fallback"
    return None, log


# ---------- Output ----------

def ensure_sources(payload: dict) -> None:
    payload.setdefault("sources", {})
    payload["sources"]["images"] = {
        "name": "Smithsonian Open Access",
        "url": "https://www.si.edu/openaccess",
        "license": "CC0 (public domain)",
        "attribution": (
            "Images from the Smithsonian Open Access collection, dedicated to "
            "the public domain under CC0."
        ),
        "fetched_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "seed_strategy": "episode title (longest substantive word), themed fallback pool",
    }


def write_log(entries: list[dict]) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOG_PATH.write_text(
        json.dumps(
            {
                "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
                "episodes": entries,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def _episode_label(season: object, ep: dict) -> str:
    """Format an "S01E03" label tolerant of two-parters (no_in_season can be
    e.g. '23 24') or other non-int values from the Wikipedia parser.
    """
    s_str = str(season) if season is not None else "?"
    try:
        s_part = f"S{int(s_str):02d}"
    except (TypeError, ValueError):
        s_part = f"S{s_str}"
    e_raw = str(ep.get("no_in_season") or "").strip() or "?"
    try:
        e_part = f"E{int(e_raw):02d}"
    except (TypeError, ValueError):
        e_part = f"E{e_raw}"
    return f"{s_part}{e_part}"


def print_summary(
    matched: int,
    total: int,
    by_outcome: Counter,
    by_season_total: Counter,
    by_season_match: Counter,
) -> None:
    pct = (matched / total * 100) if total else 0
    print("\n--- Summary ---")
    print(f"Images attached: {matched}/{total} ({pct:.0f}%)")
    print("By outcome:")
    for k, v in by_outcome.most_common():
        print(f"  {k}: {v}")
    print("Per-season match rate:")
    for s in sorted(by_season_total):
        m = by_season_match[s]
        t = by_season_total[s]
        sp = (m / t * 100) if t else 0
        print(f"  Season {s}: {m}/{t} ({sp:.0f}%)")
    print(f"\nDetailed log: {LOG_PATH}")


# ---------- Main ----------

def main() -> int:
    api_key = load_api_key()
    payload = load_episodes()
    ensure_sources(payload)

    # Deterministic randomness for fallback ordering, so repeat runs are
    # stable unless new episodes appear.
    random.seed(20260417)

    log_entries: list[dict] = []
    by_outcome: Counter = Counter()
    by_season_total: Counter = Counter()
    by_season_match: Counter = Counter()

    total = 0
    matched = 0
    skipped = 0
    for season in payload.get("seasons", []):
        s_no = season.get("season")
        for ep in season.get("episodes", []):
            title = (ep.get("title") or "").strip()
            # Skip phantom rows (empty title and empty episode number) that
            # the Wikipedia table parser occasionally picks up.
            no_in_season_raw = str(ep.get("no_in_season") or "").strip()
            if not title and not no_in_season_raw:
                skipped += 1
                continue

            total += 1
            by_season_total[s_no] += 1
            print(f"  {_episode_label(s_no, ep)}: {title!r}")
            image, log = resolve_image(title, api_key)
            log["season"] = s_no
            log["no_in_season"] = ep.get("no_in_season")
            log["no_overall"] = ep.get("no_overall")
            log_entries.append(log)
            by_outcome[log["outcome"]] += 1
            if image:
                ep["image"] = image
                by_season_match[s_no] += 1
                matched += 1
            else:
                ep["image"] = None

    if skipped:
        print(f"\n(Skipped {skipped} phantom row(s) with no title or episode number.)")

    save_episodes(payload)
    write_log(log_entries)
    print_summary(matched, total, by_outcome, by_season_total, by_season_match)
    return 0


if __name__ == "__main__":
    sys.exit(main())
