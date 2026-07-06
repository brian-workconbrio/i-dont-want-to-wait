# Change Log

All notable changes to **I Don't Want to Wait — A Dawson's Creek Time Capsule**
are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
This is a fan project without formal version releases, so entries are grouped
by date (most recent first).

## 2026-07-06

### Fixed
- **Two-part series finale parsing.** Wikipedia renders the finale
  ("All Good Things…") as one combined episode using `rowspan`, padding the gap
  with empty placeholder rows. The parser previously turned those placeholders
  into two blank "Untitled" episodes and failed to attach the finale's
  synopsis. It now skips the placeholder rows and finds the shared summary past
  them. Two-part episode numbers are combined into a range (`23–24`, `127–128`).
- **Refreshes no longer wipe enrichment.** Re-running `fetch_episodes.py` used
  to overwrite `episodes.json`, discarding the New York Times / Smithsonian
  data and attribution merged in by `fetch_news.py` / `fetch_images.py`. The
  fetcher now carries forward the `news`, `image`, and `sources` data from any
  existing file, matched by `(season, title)`.
- **Restored full Smithsonian image coverage.** A stale intermediate restore
  had left only 53 of 127 episodes with an image; recovered the complete set
  from history so every episode again has one (127/127).

### Added
- An "About This Project" link in the footer, pointing to the repository
  README on GitHub (in preparation for the GitHub Pages deployment).
- Parser tests covering the two-part finale and enrichment preservation
  (`scripts/test_parser.py`).

## 2026-07-03

### Added
- **Episode search** across every season by title and synopsis, with match
  highlighting and a results count.

### Changed
- **Late-'90s "time capsule" redesign** of the front-end: beveled buttons,
  sunken inputs, a tiled backdrop, a content "window," a scrolling marquee, and
  an LCD-style hit counter.
- Ignore the Claude Code preview-server config (`.claude/launch.json`).

### Fixed
- Air-date parsing so episode dates display and sort correctly.

## 2026-05-12

### Added
- **Initial release.** Static episode browser for all six seasons of
  Dawson's Creek, built from Wikipedia data.
- Per-episode detail panel juxtaposing each episode with:
  - a New York Times "on this day" headline from its original air date
    (NYT Archive API), and
  - a public-domain image from the Smithsonian Open Access collection.
- Data pipeline scripts: `fetch_episodes.py`, `fetch_news.py`,
  `fetch_images.py`, and `refresh_all.py`.
