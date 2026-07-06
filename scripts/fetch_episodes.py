"""
fetch_episodes.py

Fetch Dawson's Creek episode data from Wikipedia and write a clean JSON file
that the static site can consume.

Data source:
    List of Dawson's Creek episodes
    https://en.wikipedia.org/wiki/List_of_Dawson%27s_Creek_episodes

Wikipedia content is licensed under CC BY-SA 4.0. Attribution is written into
the output JSON and surfaced in the site footer.

Usage (Windows, from the project root):
    python -m venv venv
    venv\\Scripts\\activate
    pip install -r requirements.txt
    python scripts\\fetch_episodes.py
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup, Tag

WIKI_API = "https://en.wikipedia.org/w/api.php"
SOURCE_PAGE = "List of Dawson's Creek episodes"
SOURCE_URL = "https://en.wikipedia.org/wiki/List_of_Dawson%27s_Creek_episodes"

USER_AGENT = "i-dont-want-to-wait/0.1 (Dawson's Creek fan-site learning project)"

COLUMN_ALIASES = {
    "no.overall": "no_overall",
    "no.": "no_in_season",
    "no.inseason": "no_in_season",
    "title": "title",
    "directedby": "directed_by",
    "writtenby": "written_by",
    "originalairdate": "air_date_display",
    "originalreleasedate": "air_date_display",
    "prod.code": "prod_code",
    "productioncode": "prod_code",
    "u.s.viewers(millions)": "us_viewers_millions",
}


def normalize_header(text):
    text = re.sub(r"\[.*?\]", "", text)
    return re.sub(r"\s+", "", text).lower().strip()


def fetch_parsed_html(page_title):
    params = {
        "action": "parse",
        "page": page_title,
        "prop": "text",
        "format": "json",
        "formatversion": "2",
        "redirects": "1",
    }
    headers = {"User-Agent": USER_AGENT}
    resp = requests.get(WIKI_API, params=params, headers=headers, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError("Wikipedia API error: %s" % data["error"])
    return data["parse"]["text"]


def resolve_columns(table):
    columns = {}
    first_row = table.find("tr")
    if not first_row:
        return columns
    for idx, cell in enumerate(first_row.find_all(["th", "td"])):
        key = normalize_header(cell.get_text(" ", strip=True))
        if key in COLUMN_ALIASES:
            columns[COLUMN_ALIASES[key]] = idx
    return columns


def clean_text(node):
    if node is None:
        return ""
    text = node.get_text(" ", strip=True)
    text = re.sub(r"\[[^\]]+\]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def extract_iso_date(cell):
    if cell is None:
        return ""
    span = cell.find("span", class_="bday")
    if span:
        return span.get_text(strip=True)
    raw = clean_text(cell)
    for fmt in ("%B %d, %Y", "%d %B %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def extract_display_date(cell):
    if cell is None:
        return ""
    clone = BeautifulSoup(str(cell), "html.parser")
    # Wikipedia wraps the machine-readable ISO date in a hidden microformat
    # span, e.g.:
    #   January 20, 1998<span style="display:none">(<span class="bday">
    #   1998-01-20</span>)</span>
    # Removing only the .bday span leaves the wrapper's "( )" behind, so drop
    # the whole hidden wrapper when there is one, else the bare span.
    for bday in clone.select("span.bday"):
        parent = bday.parent
        style = (parent.get("style") or "").replace(" ", "").lower() if parent else ""
        (parent if "display:none" in style else bday).decompose()
    # Safety net: collapse any leftover empty parenthetical.
    text = re.sub(r"\(\s*\)", "", clean_text(clone))
    return re.sub(r"\s+", " ", text).strip()


def combine_episode_numbers(text):
    # Two-part episodes render their numbers in one cell, e.g. "23 24" or
    # "127 128". Present them as a range ("23-24") using an en dash.
    parts = text.split()
    if len(parts) >= 2 and all(p.isdigit() for p in parts):
        return "–".join(parts)
    return text


def parse_episode_row(row, columns):
    cells = row.find_all(["th", "td"])
    episode = {}

    def cell_at(field):
        idx = columns.get(field)
        if idx is None or idx >= len(cells):
            return None
        return cells[idx]

    for field in ("no_overall", "no_in_season"):
        text = clean_text(cell_at(field))
        episode[field] = int(text) if text.isdigit() else combine_episode_numbers(text)

    episode["prod_code"] = clean_text(cell_at("prod_code"))

    title_cell = cell_at("title")
    if title_cell is not None:
        raw_title = clean_text(title_cell)
        episode["title"] = raw_title.strip('"').strip("\u201c\u201d")
    else:
        episode["title"] = ""

    episode["directed_by"] = clean_text(cell_at("directed_by"))
    episode["written_by"] = clean_text(cell_at("written_by"))

    air_cell = cell_at("air_date_display")
    episode["air_date"] = extract_iso_date(air_cell)
    episode["air_date_display"] = extract_display_date(air_cell)

    viewers_cell = cell_at("us_viewers_millions")
    if viewers_cell is not None:
        text = clean_text(viewers_cell)
        try:
            episode["us_viewers_millions"] = float(text)
        except ValueError:
            episode["us_viewers_millions"] = text or None

    return episode


def parse_episode_tables(html):
    soup = BeautifulSoup(html, "html.parser")
    tables = soup.select("table.wikiepisodetable")
    if not tables:
        raise RuntimeError("No wikiepisodetable tables found.")

    seasons = []
    season_number = 0
    for table in tables:
        columns = resolve_columns(table)
        if "no_overall" not in columns or "title" not in columns:
            continue

        season_number += 1
        episodes = []
        rows = table.find_all("tr")
        i = 0
        while i < len(rows):
            row = rows[i]
            classes = row.get("class", []) or []
            if "vevent" in classes:
                # Two-part episodes (e.g. the series finale) span their No./
                # Title cells with rowspan and leave empty placeholder vevent
                # rows behind. Those carry no episode data - skip them so they
                # don't become blank "Untitled" entries.
                if not row.find_all(["th", "td"]):
                    i += 1
                    continue

                episode = parse_episode_row(row, columns)

                # The summary row normally follows immediately, but for a
                # combined two-part episode the empty placeholder vevent rows
                # sit between the episode and its summary. Skip past them to
                # find the real synopsis.
                synopsis = ""
                j = i + 1
                while j < len(rows):
                    nxt = rows[j]
                    nxt_classes = nxt.get("class", []) or []
                    if "expand-child" in nxt_classes:
                        summary_div = nxt.find("div", class_="shortSummaryText") or nxt.find("td")
                        synopsis = clean_text(summary_div)
                        break
                    # A blank placeholder vevent is part of this same episode.
                    if "vevent" in nxt_classes and not nxt.find_all(["th", "td"]):
                        j += 1
                        continue
                    # Anything else (the next real episode) means no summary.
                    break

                episode["synopsis"] = synopsis
                episodes.append(episode)
                # Jump past the placeholder rows and the summary we consumed.
                i = j + 1 if synopsis else i + 1
                continue
            i += 1

        if episodes:
            seasons.append({"season": season_number, "episodes": episodes})

    return seasons


# Fields this script produces from Wikipedia. Any other key on an existing
# episode (e.g. "news", "image") is enrichment added by fetch_news.py /
# fetch_images.py and is carried forward across a refresh - see
# preserve_enrichment().
OWN_EPISODE_FIELDS = frozenset({
    "no_overall", "no_in_season", "prod_code", "title", "directed_by",
    "written_by", "air_date", "air_date_display", "us_viewers_millions",
    "synopsis",
})


def episode_key(season_number, episode):
    # Titles are stable across refreshes (unlike the two-part finale's episode
    # numbers), so match on (season, title). Lower/strip guards against
    # incidental whitespace or casing differences.
    return season_number, (episode.get("title") or "").strip().lower()


def load_existing(out_path):
    """Read a prior episodes.json, if any, returning its parsed contents so we
    can preserve enrichment. Returns None when absent or unreadable."""
    if not out_path.exists():
        return None
    try:
        return json.loads(out_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print("  Warning: could not read existing %s (%s); "
              "enrichment will not be preserved." % (out_path.name, exc))
        return None


def preserve_enrichment(seasons, previous):
    """Carry forward enrichment fields (news, image, ...) from a previous
    episodes.json onto freshly-parsed episodes, matched by (season, title).
    Rebuilding from Wikipedia would otherwise drop data merged in by the
    fetch_news.py / fetch_images.py steps. Returns the count of episodes that
    received preserved fields."""
    if not previous:
        return 0
    extras_by_key = {}
    for season in previous.get("seasons", []):
        s_no = season.get("season")
        for ep in season.get("episodes", []):
            extra = {k: v for k, v in ep.items() if k not in OWN_EPISODE_FIELDS}
            if extra:
                extras_by_key[episode_key(s_no, ep)] = extra

    applied = 0
    for season in seasons:
        for ep in season["episodes"]:
            extra = extras_by_key.get(episode_key(season["season"], ep))
            if extra:
                for key, value in extra.items():
                    ep.setdefault(key, value)
                applied += 1
    return applied


def build_output(seasons, sources=None):
    total_episodes = sum(len(s["episodes"]) for s in seasons)
    payload = {
        "source": {
            "title": SOURCE_PAGE,
            "url": SOURCE_URL,
            "license": "CC BY-SA 4.0",
            "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
            "attribution": (
                "Episode data adapted from Wikipedia's \"List of Dawson's Creek "
                "episodes,\" used under the Creative Commons Attribution-"
                "ShareAlike 4.0 License."
            ),
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
        "counts": {"seasons": len(seasons), "episodes": total_episodes},
        "seasons": seasons,
    }
    # Preserve the enrichment-source attribution block (NYT / Smithsonian).
    if sources:
        payload["sources"] = sources
    return payload


def main():
    project_root = Path(__file__).resolve().parent.parent
    out_dir = project_root / "docs" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "episodes.json"

    print("Fetching %r from Wikipedia..." % SOURCE_PAGE)
    html = fetch_parsed_html(SOURCE_PAGE)

    print("Parsing episode tables...")
    seasons = parse_episode_tables(html)

    # A refresh rebuilds episodes from Wikipedia; carry forward the news/image
    # enrichment (and its attribution) from any existing file so we don't wipe
    # what fetch_news.py / fetch_images.py added.
    previous = load_existing(out_path)
    preserved = preserve_enrichment(seasons, previous)
    if previous is not None:
        total = sum(len(s["episodes"]) for s in seasons)
        print("Preserved enrichment for %d of %d episodes." % (preserved, total))

    payload = build_output(seasons, (previous or {}).get("sources"))

    out_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("Wrote %d episodes across %d seasons to %s" % (
        payload["counts"]["episodes"],
        payload["counts"]["seasons"],
        out_path,
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
