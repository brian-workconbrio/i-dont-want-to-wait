# I Don't Want to Wait
From Brian:

1998 has been on my mind a lot. I learned from an internet post that you can reuse a calendar from that year in 2026 because the dates match up. Then there was the "Iris" meme. In springtime, I pumped myself up with "Ray of Light," released by Madona in 1998. <em>Dawson's Creek</em> first aired the same year. To learn how to work with Claude, Git, Github,Python, and public APIs, I decided to focus on a topic I'm interested in!

This project creates a <em>Dawson's Creek</em> time capsule. It pulls synopses of every episode from Wikipedia, juxtaposes it with news from the episode's initial air date (sourced from <em>The New York Times</em>),and for a little visual stimulation, displays a public-domain image from The Smithsonian Open Access Collection loosely inspired by the episode title.

From Claude:

**Status:** v1 &mdash; episode browser working, with News (NYT Archive) and
Image (Smithsonian Open Access) panels wired up via the fetcher scripts.
Both panels require free API keys (see **Setup** below) and fall back
gracefully in the UI when data is missing.

This is a non-commercial fan / learning project.

## What's here

```
i-dont-want-to-wait/
├─ scripts/
│  ├─ fetch_episodes.py     # Pull episode data from the Wikipedia API
│  ├─ fetch_news.py         # Enrich episodes.json with NYT Archive headlines
│  ├─ fetch_images.py       # Enrich episodes.json with Smithsonian CC0 images
│  ├─ refresh_all.py        # Orchestrator: runs all three in order
│  ├─ serve.ps1             # PowerShell helper: serve docs/ on localhost
│  ├─ test_parser.py        # Offline test for the Wikipedia HTML parser
│  └─ test_enrichment.py    # Offline tests for news + image helpers
├─ docs/                    # Published by GitHub Pages
│  ├─ index.html
│  ├─ styles.css
│  ├─ app.js
│  └─ data/
│     └─ episodes.json      # Generated/enriched by the scripts above
├─ data/
│  ├─ raw/                  # Per-month NYT Archive cache (gitignored)
│  └─ image_fetch_log.json  # Per-episode image-fetch diagnostics (gitignored)
├─ .env.example             # Template for API keys (copy to .env)
├─ requirements.txt
├─ .gitignore
└─ README.md
```

The `docs/` folder is what ships to the web. Everything else is build-time
tooling that stays in the repo but isn't served. The `data/raw/` cache and
`.env` are both gitignored.

## Data sources &amp; attribution

| Panel         | Source                                   | License                                                                              |
|---------------|------------------------------------------|--------------------------------------------------------------------------------------|
| Episode guide | [Wikipedia][wiki]                        | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) &mdash; attributed in footer |
| On this day   | [NYT Archive API][nyt]                   | Headlines, bylines, abstracts, and a link back to nytimes.com only &mdash; we do not store article bodies. |
| Image of day  | [Smithsonian Open Access][si]            | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) &mdash; public domain.     |

Every active source writes its attribution into `episodes.json` under
`source` (Wikipedia) and `sources.news` / `sources.images` (NYT, Smithsonian).
The site footer stitches all of these together on every page load, so
attribution stays accurate even if you turn a fetcher off.

[wiki]: https://en.wikipedia.org/wiki/List_of_Dawson%27s_Creek_episodes
[nyt]: https://developer.nytimes.com/docs/archive-product/1/overview
[si]: https://www.si.edu/openaccess

## Setup (Windows)

1. Clone the repo and `cd` into it:

   ```powershell
   git clone https://github.com/brian-workconbrio/i-dont-want-to-wait.git
   cd i-dont-want-to-wait
   ```

2. Create and activate a virtual environment:

   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. Copy the env template and paste in your API keys:

   ```powershell
   copy .env.example .env
   notepad .env
   ```

   - **`NYT_API_KEY`** &mdash; [developer.nytimes.com](https://developer.nytimes.com/).
     Create an app and enable **Archive API**. Free tier is fine.
   - **`DATA_GOV_API_KEY`** &mdash; [api.data.gov/signup](https://api.data.gov/signup/).
     Same key powers Smithsonian Open Access and other federal APIs.

   `.env` is gitignored; `.env.example` stays in source as the template.

5. Populate `docs/data/episodes.json`. There are two ways:

   Run all three fetchers in order (Wikipedia, then NYT, then Smithsonian):

   ```powershell
   python scripts\refresh_all.py
   ```

   Or run them one at a time:

   ```powershell
   python scripts\fetch_episodes.py
   python scripts\fetch_news.py
   python scripts\fetch_images.py
   ```

   You can also skip individual steps with `refresh_all.py`, e.g.
   `--skip-news` or `--skip-images`. The NYT fetcher caches one file per
   `(year, month)` under `data/raw/`, so re-runs don't re-hit the NYT API.

   The `fetch_news.py` and `fetch_images.py` writes are atomic
   (temp file + `os.replace` + a `.bak` snapshot), so an interrupted run
   won't corrupt `episodes.json`.

6. Preview the site locally. From the project root, either run the helper
   script:

   ```powershell
   .\scripts\serve.ps1
   ```

   Or call Python directly:

   ```powershell
   python -m http.server 8000 --directory docs
   ```

   Either way, open `http://localhost:8000` in your browser. Leave the
   server's terminal alone and use a separate one (VS Code: **Terminal
   → Split Terminal**) for anything else &mdash; closing the terminal
   shuts the server down.

   If PowerShell refuses to run the helper script (`"running scripts is
   disabled on this system"`), enable local scripts once per user:

   ```powershell
   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
   ```

## Running the offline tests

Two test scripts run without hitting the network &mdash; good for CI or a
quick pre-push sanity check:

```powershell
python scripts\test_parser.py       # Wikipedia HTML parser
python scripts\test_enrichment.py   # NYT + Smithsonian helpers
```

## Publishing to GitHub Pages

1. Push the repo to GitHub (public or private both work for Pages on personal
   accounts).
2. In the repo on GitHub, go to **Settings -&gt; Pages**.
3. Under **Build and deployment**:
   - Source: **Deploy from a branch**
   - Branch: **main**, folder: **/docs**
4. Save. Within a minute or two your site will be live at
   `https://<your-username>.github.io/i-dont-want-to-wait/`.

Every push to `main` that touches `docs/` will redeploy automatically.

## How the image step picks images

`fetch_images.py` seeds the Smithsonian search from the **episode title**
(longest substantive word, with articles and Dawson's Creek character
names stripped). For each seed it runs a tiered Smithsonian query and
stops at the first hit:

1. `painting`/`photograph`/`watercolor` AND the keyword, restricted to
   art-focused units (SAAM, NPG, CHNDM, HMSG, FSG, ACM, NMAAHC, AAA).
2. The keyword alone, restricted to those same art units.
3. The keyword alone, no unit restriction.

If the title produces no usable keyword (or none of the tiers hits), the
script falls through a themed pool of coastal / New England / Americana
terms (`harbor`, `lighthouse`, `sunset`, `Cape Cod`, ...). Image reuse
across episodes is allowed.

Each run prints a summary (overall match rate, per-season match rate,
breakdown by outcome) and writes a per-episode log to
`data/image_fetch_log.json` so you can spot-check which titles missed
and which fell through to the fallback pool. Both the cache and the log
are gitignored; tweak `FALLBACK_KEYWORDS`, `ART_UNIT_CODES`,
`ART_PREFIXES`, or `CHARACTER_NAMES` at the top of `fetch_images.py` to
steer the results.

## What's next

- [x] NYT Archive API integration &mdash; fetch the front-page headline for
      each air date and render it in the "On this day" panel.
- [x] Smithsonian Open Access image lookup, keyed off the episode title,
      with a tiered art-museum query and a themed fallback pool.
- [ ] Polish the front-end design.
- [ ] Client-side search across episode titles + synopses.
- [ ] Character guide.
- [ ] Optional map panel for the Capeside-inspired filming locations.

## License

Code: MIT (see `LICENSE` once added).
Data: per source tables above.
