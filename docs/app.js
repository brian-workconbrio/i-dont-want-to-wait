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
    nav: document.getElementById("season-nav"),
    grid: document.getElementById("episode-grid"),
    empty: document.getElementById("empty-state"),
    detail: document.getElementById("episode-detail"),
    detailClose: document.getElementById("detail-close"),
    detailSeason: document.getElementById("detail-season"),
    detailTitle: document.getElementById("detail-title"),
    detailMeta: document.getElementById("detail-meta"),
    detailSynopsis: document.getElementById("detail-synopsis"),
    newsBody: document.getElementById("panel-news-body"),
    imageBody: document.getElementById("panel-image-body"),
    attribution: document.getElementById("attribution"),
  };

  const state = {
    data: null,
    activeSeason: null,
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

  function selectSeason(seasonNumber) {
    state.activeSeason = seasonNumber;
    els.nav.querySelectorAll("button").forEach((btn) => {
      const isActive = Number(btn.dataset.season) === seasonNumber;
      btn.setAttribute("aria-current", isActive ? "true" : "false");
    });
    const season = state.data.seasons.find((s) => s.season === seasonNumber);
    renderEpisodeGrid(season ? season.episodes : [], seasonNumber);
  }

  // ---------- Episode grid ----------

  function renderEpisodeGrid(episodes, seasonNumber) {
    els.grid.innerHTML = "";
    if (!episodes.length) {
      els.grid.hidden = true;
      return;
    }
    els.grid.hidden = false;
    episodes.forEach((ep) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "episode-card";
      const epNum = String(ep.no_in_season || "").padStart(2, "0");
      const sNum = String(seasonNumber).padStart(2, "0");
      card.innerHTML = `
        <span class="ep-number">S${sNum} &middot; E${epNum}</span>
        <h3 class="ep-title">${escapeHtml(ep.title || "Untitled")}</h3>
        <span class="ep-airdate">${escapeHtml(ep.air_date_display || "")}</span>
      `;
      card.addEventListener("click", () => showEpisodeDetail(ep, seasonNumber));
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

    els.detail.hidden = false;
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

  function hideDetail() {
    els.detail.hidden = true;
  }

  // ---------- Boot ----------

  async function init() {
    els.detailClose.addEventListener("click", hideDetail);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !els.detail.hidden) hideDetail();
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

    renderSeasonNav(seasons);
    selectSeason(seasons[0].season);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
