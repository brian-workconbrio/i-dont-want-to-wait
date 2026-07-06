"""
test_parser.py

Quick sanity check for fetch_episodes.parse_episode_tables. Feeds the parser
a small hand-crafted HTML fixture that mirrors Wikipedia's wikiepisodetable
structure, and asserts that the expected fields come out clean.

Run from the project root:
    python scripts\\test_parser.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_episodes import (  # noqa: E402
    build_output,
    parse_episode_tables,
    preserve_enrichment,
)

FIXTURE = """
<div>
  <table class="wikitable plainrowheaders wikiepisodetable">
    <tbody>
      <tr>
        <th>No. overall</th>
        <th>No. in season</th>
        <th>Title</th>
        <th>Directed by</th>
        <th>Written by</th>
        <th>Original air date</th>
        <th>Prod. code</th>
      </tr>
      <tr class="vevent module-episode-list-row">
        <th scope="row">1</th>
        <td>1</td>
        <td class="summary">&quot;Pilot&quot;</td>
        <td>Steve Miner</td>
        <td>Kevin Williamson</td>
        <td><span style="white-space:nowrap">January 20, 1998<span style="display:none">(<span class="bday dtstart published updated">1998-01-20</span>)</span></span></td>
        <td>101</td>
      </tr>
      <tr class="expand-child">
        <td colspan="7">
          <div class="shortSummaryText">
            Dawson and Joey confront the fact that their lifelong friendship
            may be changing as new girl Jen arrives in Capeside.
          </div>
        </td>
      </tr>
      <tr class="vevent module-episode-list-row">
        <th scope="row">2</th>
        <td>2</td>
        <td class="summary">&quot;Dance&quot;</td>
        <td>Steve Robman</td>
        <td>Kevin Williamson</td>
        <td><span class="bday dtstart published updated">1998-01-27</span>January 27, 1998</td>
        <td>102</td>
      </tr>
      <tr class="expand-child">
        <td colspan="7">
          <div class="shortSummaryText">
            The school dance creates new tensions among the group.
          </div>
        </td>
      </tr>
    </tbody>
  </table>
</div>
"""


# A two-part episode: Wikipedia spans the No./Title cells with rowspan and
# emits empty placeholder <tr class="vevent"> rows to fill the visual gap,
# with the shared summary sitting after them. The parser must yield ONE
# episode (not blank phantoms), combine the numbers, and still find the
# synopsis past the placeholders.
TWO_PART_FIXTURE = """
<div>
  <table class="wikitable plainrowheaders wikiepisodetable">
    <tbody>
      <tr>
        <th>No. overall</th>
        <th>No. in season</th>
        <th>Title</th>
        <th>Directed by</th>
        <th>Written by</th>
        <th>Original air date</th>
        <th>Prod. code</th>
      </tr>
      <tr class="vevent module-episode-list-row">
        <th scope="row" rowspan="2">127 128</th>
        <td rowspan="2">23 24</td>
        <td class="summary" rowspan="2">&quot;All Good Things... ...Must Come to An End&quot;</td>
        <td>James Whitmore Jr.</td>
        <td>Kevin Williamson &amp; Maggie Friedman</td>
        <td><span class="bday dtstart published updated">2003-05-14</span>May 14, 2003</td>
        <td>623</td>
      </tr>
      <tr class="vevent module-episode-list-row"></tr>
      <tr class="vevent module-episode-list-row"></tr>
      <tr class="expand-child">
        <td colspan="7">
          <div class="shortSummaryText">
            Five years later, the friends reunite in Capeside for a wedding.
          </div>
        </td>
      </tr>
    </tbody>
  </table>
</div>
"""


def test_basic_parse():
    seasons = parse_episode_tables(FIXTURE)
    assert len(seasons) == 1, f"expected 1 season, got {len(seasons)}"

    episodes = seasons[0]["episodes"]
    assert len(episodes) == 2, f"expected 2 episodes, got {len(episodes)}"

    ep1 = episodes[0]
    assert ep1["no_overall"] == 1, ep1
    assert ep1["no_in_season"] == 1, ep1
    assert ep1["title"] == "Pilot", ep1
    assert ep1["directed_by"] == "Steve Miner", ep1
    assert ep1["written_by"] == "Kevin Williamson", ep1
    assert ep1["air_date"] == "1998-01-20", ep1
    assert ep1["air_date_display"] == "January 20, 1998", ep1
    assert ep1["prod_code"] == "101", ep1
    assert "Capeside" in ep1["synopsis"], ep1

    ep2 = episodes[1]
    assert ep2["title"] == "Dance", ep2
    assert ep2["air_date"] == "1998-01-27", ep2
    assert ep2["air_date_display"] == "January 27, 1998", ep2
    assert "school dance" in ep2["synopsis"].lower(), ep2

    print("OK - basic parse produced expected output")


def test_two_part_episode():
    seasons = parse_episode_tables(TWO_PART_FIXTURE)
    episodes = seasons[0]["episodes"]
    # The empty placeholder vevent rows must NOT become blank episodes.
    assert len(episodes) == 1, f"expected 1 combined episode, got {len(episodes)}"

    ep = episodes[0]
    assert ep["no_overall"] == "127–128", ep      # en dash
    assert ep["no_in_season"] == "23–24", ep
    assert ep["title"] == "All Good Things... ...Must Come to An End", ep
    assert ep["air_date"] == "2003-05-14", ep
    # Synopsis lives after the placeholder rows; it must still be attached.
    assert "reunite" in ep["synopsis"].lower(), ep

    print("OK - two-part episode combined without blank phantoms")


def test_preserve_enrichment():
    # Freshly parsed (no enrichment yet); note the finale's episode number
    # format differs from the previous file to prove matching is title-based.
    seasons = [
        {"season": 1, "episodes": [
            {"no_overall": 1, "no_in_season": 1, "title": "Pilot", "synopsis": "a"},
            {"no_overall": "127–128", "no_in_season": "23–24",
             "title": "All Good Things... ...Must Come to An End", "synopsis": "b"},
        ]},
    ]
    previous = {
        "sources": {"news": {"name": "The New York Times"}, "images": {"name": "SI"}},
        "seasons": [
            {"season": 1, "episodes": [
                {"no_overall": 1, "no_in_season": 1, "title": "Pilot",
                 "news": {"headline": "H"}, "image": {"image_url": "u"}},
                {"no_overall": "127 128", "no_in_season": "23 24",
                 "title": "All Good Things... ...Must Come to An End",
                 "news": {"headline": "Finale"}},
            ]},
        ],
    }

    applied = preserve_enrichment(seasons, previous)
    assert applied == 2, f"expected 2 enriched, got {applied}"

    pilot = seasons[0]["episodes"][0]
    assert pilot["news"]["headline"] == "H", pilot
    assert pilot["image"]["image_url"] == "u", pilot

    finale = seasons[0]["episodes"][1]
    # Matched by title despite "23 24" -> "23-24" number change.
    assert finale["news"]["headline"] == "Finale", finale
    assert "image" not in finale, finale  # previous had none

    payload = build_output(seasons, previous.get("sources"))
    assert payload["sources"]["news"]["name"] == "The New York Times", payload

    # No previous file -> nothing preserved, and sources stays absent.
    fresh = [{"season": 1, "episodes": [{"title": "Pilot", "synopsis": "a"}]}]
    assert preserve_enrichment(fresh, None) == 0
    assert "sources" not in build_output(fresh)

    print("OK - enrichment and sources preserved across a refresh")


def run() -> int:
    test_basic_parse()
    test_two_part_episode()
    test_preserve_enrichment()
    print("All parser tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(run())
