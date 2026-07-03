// app.js - front-end for the Dawson's Creek time capsule site.
// Loads episodes.json and renders season tabs, an episode grid, and a detail
// panel. The detail panel has three sections per episode: the Wikipedia-sourced
// synopsis, a New York Times "on this day" headline, and a Smithsonian Open
// Access image. All three are rendered gracefully when data is missing.

(function () {
  "use strict";

  const DATA_URL = "data/episodes.json";

  const els = {
    status: document.getElementById("status"),
    controls: document.getElementById("controls"),
    searchInput: document.getElementById("search-input"),
    searchClear: document.getElementById("search-clear"),
    resultsInfo: document.getElementById("results-info"),
    nav: document.getElementById("season-nav"),
    grid: document.getElementById("episode-grid"),
    empty: document.getElementById("empty-state"),
    detail: document.getElementById("episode-detail"),
    overlay: document.getElementById("detail-overlay"),
    detailClose: document.getElementById("detail-close"),
    detailSeason: document.getElementById("detail-season"),
    detailTitle: document.getElementById("detail-title"),
    detailMeta: document.getElementById("detail-meta"),
    detailSynopsis: document.getElementById("detail-synopsis"),
    newsBody: document.getElementById("panel-news-body"),
    imageBody: document.getElementById("panel-image-body"),
    attribution: document.getElementById("attribution"),
    hitCounter: document.getElementById("hit-counter"),
  };

  const state = {
    data: null,
    activeSeason: null,
    query: "",
  };

  function setStatus(message) {
    els.status.hidden = !message;
    if (message) els.status.innerHTML = `<p>${message}</p>`;
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]));
  }

  // ---------- Attribution ----------

  function renderAttribution(data) {
    // episodes.json carries a `source` (Wikipedia) and optionally a `sources`
    // map with "news" and "images" entries. Combine them in the footer.
    const parts = [];
    if (data.source && data.source.attribution) {
      const link = data.source.url
        ? ` <a href="${data.source.url}" target="_blank" rel="noopener">View on Wikipedia</a>.`
        : "";
      parts.push(data.source.attribution + link);
    }
    const sources = data.sources || {};
    if (sources.news && sources.news.attribution) {
      parts.push(sources.news.attribution);
    }
    if (sources.images && sources.images.attribution) {
      parts.push(sources.images.attribution);
    }
    els.attribution.innerHTML = parts.join(" <br> ");
  }

  // ---------- Season nav ----------

  function renderSeasonNav(seasons) {
    els.nav.innerHTML = "";
    seasons.forEach((season) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = `Season ${season.season}`;
      btn.addEventListener("click", () => selectSeason(season.season));
      btn.dataset.season = String(season.season);
      els.nav.appendChild(btn);
    });
    els.nav.hidden = seasons.length === 0;
  }

  function highlightSeason(seasonNumber) {
    els.nav.querySelectorAll("button").forEach((btn) => {
      const isActive = Number(btn.dataset.season) === seasonNumber;
      btn.setAttribute("aria-current", isActive ? "true" : "false");
    });
  }

  function selectSeason(seasonNumber) {
    state.activeSeason = seasonNumber;
    clearSearch();
    highlightSeason(seasonNumber);
    renderActiveSeason();
  }

  function renderActiveSeason() {
    els.resultsInfo.hidden = true;
    const season = state.data.seasons.find((s) => s.season === state.activeSeason);
    const entries = (season ? season.episodes : []).map((ep) => ({
      episode: ep,
      season: state.activeSeason,
    }));
    renderEpisodeGrid(entries, "");
  }

  // ---------- Search ----------

  function searchEpisodes(query) {
    const entries = [];
    (state.data.seasons || []).forEach((season) => {
      (season.episodes || []).forEach((ep) => {
        const haystack = `${ep.title || ""} ${ep.synopsis || ""}`.toLowerCase();
        if (haystack.includes(query)) {
          entries.push({ episode: ep, season: season.season });
        }
      });
    });
    return entries;
  }

  function onSearchInput() {
    const raw = els.searchInput.value;
    state.query = raw;
    const query = raw.trim().toLowerCase();
    els.searchClear.hidden = query === "";

    if (!query) {
      highlightSeason(state.activeSeason);
      renderActiveSeason();
      return;
    }

    // Results span every season, so no single season tab is "current."
    highlightSeason(null);
    const entries = searchEpisodes(query);
    renderEpisodeGrid(entries, query);
    renderResultsInfo(entries.length, raw.trim());
  }

  function renderResultsInfo(count, term) {
    els.resultsInfo.hidden = false;
    const noun = count === 1 ? "episode" : "episodes";
    els.resultsInfo.innerHTML = count
      ? `${count} ${noun} matching &ldquo;${escapeHtml(term)}&rdquo;`
      : `No episodes match &ldquo;${escapeHtml(term)}&rdquo;. Try another word.`;
  }

  function clearSearch() {
    state.query = "";
    els.searchInput.value = "";
    els.searchClear.hidden = true;
    els.resultsInfo.hidden = true;
  }

  // ---------- Episode grid ----------

  function highlight(text, query) {
    const safe = escapeHtml(text);
    if (!query) return safe;
    // Match against the escaped text using an escaped-then-regex-safe query so
    // highlighting can never inject markup.
    const needle = escapeHtml(query).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    try {
      return safe.replace(new RegExp(`(${needle})`, "gi"), "<mark>$1</mark>");
    } catch (e) {
      return safe;
    }
  }

  function renderEpisodeGrid(entries, query) {
    els.grid.innerHTML = "";
    if (!entries.length) {
      els.grid.hidden = true;
      return;
    }
    els.grid.hidden = false;
    entries.forEach(({ episode: ep, season }) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "episode-card";
      const epNum = String(ep.no_in_season || "").padStart(2, "0");
      const sNum = String(season).padStart(2, "0");
      card.innerHTML = `
        <span class="ep-number">S${sNum} &middot; E${epNum}</span>
        <h3 class="ep-title">${highlight(ep.title || "Untitled", query)}</h3>
        <span class="ep-airdate">${escapeHtml(ep.air_date_display || "")}</span>
      `;
      card.addEventListener("click", () => showEpisodeDetail(ep, season));
      els.grid.appendChild(card);
    });
  }

  // ---------- Detail panel ----------

  function showEpisodeDetail(ep, seasonNumber) {
    els.detailSeason.textContent = `Season ${seasonNumber} \u00b7 Episode ${ep.no_in_season || "?"}`;
    els.detailTitle.textContent = ep.title || "Untitled";

    const metaParts = [];
    if (ep.air_date_display) metaParts.push(`Aired ${ep.air_date_display}`);
    if (ep.directed_by) metaParts.push(`Directed by ${ep.directed_by}`);
    if (ep.written_by) metaParts.push(`Written by ${ep.written_by}`);
    els.detailMeta.textContent = metaParts.join(" \u00b7 ");

    els.detailSynopsis.textContent =
      ep.synopsis || "Synopsis not available yet - re-run the fetcher to pull the latest from Wikipedia.";

    renderNewsPanel(ep);
    renderImagePanel(ep);

    els.overlay.hidden = false;
    els.detail.hidden = false;
    document.body.classList.add("detail-open");
    els.detail.scrollTop = 0;
    els.detailClose.focus();
  }

  function renderNewsPanel(ep) {
    const news = ep.news;
    if (!news || !news.headline) {
      els.newsBody.innerHTML =
        '<p class="muted">No New York Times headline is on file for this air date. Re-run <code>python scripts\\fetch_news.py</code> to refresh.</p>';
      return;
    }
    const byline = news.byline ? `<p class="byline">${escapeHtml(news.byline)}</p>` : "";
    const abstract = news.abstract
      ? `<p class="abstract">${escapeHtml(news.abstract)}</p>`
      : "";
    const url = news.url
      ? `<a class="source-link" href="${escapeHtml(news.url)}" target="_blank" rel="noopener">Read on nytimes.com &rarr;</a>`
      : "";
    els.newsBody.innerHTML = `
      <p class="headline">${escapeHtml(news.headline)}</p>
      ${byline}
      ${abstract}
      ${url}
    `;
  }

  function renderImagePanel(ep) {
    const image = ep.image;
    if (!image || !image.image_url) {
      els.imageBody.innerHTML =
        '<p class="muted">No Smithsonian image loaded yet. Re-run <code>python scripts\\fetch_images.py</code> to refresh.</p>';
      return;
    }
    const keywordTag = image.keyword
      ? `<span class="keyword-tag">seed: ${escapeHtml(image.keyword)}</span>`
      : "";
    const sourceLink = image.source_url
      ? `<a href="${escapeHtml(image.source_url)}" target="_blank" rel="noopener">View at Smithsonian &rarr;</a>`
      : "";
    const credit = image.credit ? ` &middot; ${escapeHtml(image.credit)}` : "";
    const title = image.title ? escapeHtml(image.title) : "Untitled";
    els.imageBody.innerHTML = `
      <figure>
        <img src="${escapeHtml(image.image_url)}" alt="${title}" loading="lazy">
        <figcaption>
          <strong>${title}</strong>${keywordTag}<br>
          ${sourceLink}${credit}
        </figcaption>
      </figure>
    `;
  }

  // ---------- Hit counter ----------

  // A genuine global visitor count needs a backend; on static hosting the
  // honest "functional" version counts this browser's own visits via
  // localStorage. Seeded so a first-ever visit reads 001998.
  function initHitCounter() {
    if (!els.hitCounter) return;
    const KEY = "idwtw_visits";
    let visits;
    try {
      visits = (parseInt(localStorage.getItem(KEY), 10) || 0) + 1;
      localStorage.setItem(KEY, String(visits));
    } catch (e) {
      visits = 1; // storage blocked (e.g. private mode) - still show a number.
    }
    els.hitCounter.textContent = String(1997 + visits).padStart(6, "0");
  }

  function hideDetail() {
    els.detail.hidden = true;
    els.overlay.hidden = true;
    document.body.classList.remove("detail-open");
  }

  // ---------- Boot ----------

  async function init() {
    initHitCounter();
    els.detailClose.addEventListener("click", hideDetail);
    els.overlay.addEventListener("click", hideDetail);
    els.searchInput.addEventListener("input", onSearchInput);
    els.searchClear.addEventListener("click", () => {
      clearSearch();
      highlightSeason(state.activeSeason);
      renderActiveSeason();
      els.searchInput.focus();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      if (!els.detail.hidden) {
        hideDetail();
      } else if (state.query.trim()) {
        clearSearch();
        highlightSeason(state.activeSeason);
        renderActiveSeason();
      }
    });

    try {
      const resp = await fetch(DATA_URL, { cache: "no-cache" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.data = await resp.json();
    } catch (err) {
      setStatus(
        `Couldn&rsquo;t load episode data (${escapeHtml(err.message)}). ` +
          `If you just cloned the repo, run <code>python scripts\\fetch_episodes.py</code> first.`
      );
      return;
    }

    renderAttribution(state.data);
    setStatus(null);

    const seasons = (state.data.seasons || []).slice().sort((a, b) => a.season - b.season);
    if (seasons.length === 0) {
      els.empty.hidden = false;
      return;
    }

    els.controls.hidden = false;
    renderSeasonNav(seasons);
    selectSeason(seasons[0].season);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
