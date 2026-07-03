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

from fetch_episodes import parse_episode_tables  # noqa: E402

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


def run() -> int:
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

    print("OK - parser produced expected output for fixture")
    return 0


if __name__ == "__main__":
    sys.exit(run())
