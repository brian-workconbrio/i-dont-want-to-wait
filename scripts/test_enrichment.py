"""
test_enrichment.py

Offline sanity checks for logic that we can't easily run inside the sandbox
(APIs aren't reachable here). Verifies:
  - fetch_news.unique_year_months groups by (year, month)
  - fetch_news.pick_headline chooses the right article
  - fetch_images.pick_keyword returns sensible substantive words
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_news import pick_headline, unique_year_months  # noqa: E402
from fetch_images import pick_title_keyword  # noqa: E402


def test_unique_year_months():
    payload = {
        "seasons": [
            {"season": 1, "episodes": [
                {"air_date": "1998-01-20"},
                {"air_date": "1998-01-27"},
                {"air_date": "1998-02-03"},
            ]},
            {"season": 2, "episodes": [
                {"air_date": "1998-10-07"},
                {"air_date": "1999-01-13"},
            ]},
        ]
    }
    got = unique_year_months(payload)
    expected = [(1998, 1), (1998, 2), (1998, 10), (1999, 1)]
    assert got == expected, got
    print("unique_year_months: OK")


def test_pick_headline_prefers_front_page_news():
    month_payload = {
        "response": {
            "docs": [
                {  # Opinion on the same day - should lose.
                    "pub_date": "1998-01-20T10:00:00+0000",
                    "type_of_material": "Op-Ed",
                    "print_section": "A",
                    "news_desk": "Editorial",
                    "print_page": "20",
                    "headline": {"main": "Editorial: Something"},
                    "web_url": "https://nytimes.com/op",
                    "abstract": "",
                    "byline": {"original": ""},
                },
                {  # Front-page news - should win.
                    "pub_date": "1998-01-20T08:00:00+0000",
                    "type_of_material": "News",
                    "print_section": "A",
                    "news_desk": "Foreign",
                    "print_page": "1",
                    "headline": {"main": "Big News Thing"},
                    "web_url": "https://nytimes.com/big",
                    "abstract": "The big news.",
                    "byline": {"original": "By Someone"},
                },
                {  # Wrong day - should be ignored.
                    "pub_date": "1998-01-21T00:00:00+0000",
                    "type_of_material": "News",
                    "print_section": "A",
                    "news_desk": "National",
                    "print_page": "1",
                    "headline": {"main": "Next Day News"},
                    "web_url": "https://nytimes.com/next",
                },
            ]
        }
    }
    got = pick_headline(month_payload, "1998-01-20")
    assert got is not None
    assert got["headline"] == "Big News Thing", got
    assert got["url"] == "https://nytimes.com/big", got
    assert got["pub_date"] == "1998-01-20", got
    print("pick_headline (prefers front-page news): OK")


def test_pick_headline_returns_none_when_no_match():
    month_payload = {"response": {"docs": [
        {"pub_date": "1998-01-19T00:00:00+0000", "type_of_material": "News",
         "headline": {"main": "x"}, "web_url": "u"}
    ]}}
    assert pick_headline(month_payload, "1998-01-20") is None
    print("pick_headline (empty match): OK")


def test_pick_title_keyword_picks_longest_substantive():
    # "Hurricane" is the only real noun here; "the" is a stopword.
    kw = pick_title_keyword("The Hurricane")
    assert kw.lower() == "hurricane", kw
    print(f"pick_title_keyword (Hurricane): OK ({kw!r})")


def test_pick_title_keyword_breaks_ties_by_length():
    # "Reluctant" is the longest substantive word.
    kw = pick_title_keyword("The Reluctant Hero")
    assert kw.lower() == "reluctant", kw
    print(f"pick_title_keyword (Reluctant): OK ({kw!r})")


def test_pick_title_keyword_strips_character_names():
    # "Boyfriend" is the longest after stripping "Pacey".
    kw = pick_title_keyword("Pacey's Boyfriend")
    assert kw.lower() == "boyfriend", kw
    print(f"pick_title_keyword (Boyfriend): OK ({kw!r})")


def test_pick_title_keyword_returns_empty_when_only_names_or_stopwords():
    # Every word filters out -> empty result, fallback pool will take over.
    assert pick_title_keyword("Dawson and Joey") == ""
    assert pick_title_keyword("The") == ""
    print("pick_title_keyword (only-names/stopwords -> empty): OK")


def test_pick_title_keyword_handles_empty():
    assert pick_title_keyword("") == ""
    print("pick_title_keyword (empty title): OK")


if __name__ == "__main__":
    test_unique_year_months()
    test_pick_headline_prefers_front_page_news()
    test_pick_headline_returns_none_when_no_match()
    test_pick_title_keyword_picks_longest_substantive()
    test_pick_title_keyword_breaks_ties_by_length()
    test_pick_title_keyword_strips_character_names()
    test_pick_title_keyword_returns_empty_when_only_names_or_stopwords()
    test_pick_title_keyword_handles_empty()
    print("\nAll enrichment tests passed.")
