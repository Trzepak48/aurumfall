import { DOWNLOAD_URL, FALLBACK_VERSION, RELEASES_API, RELEASES_URL } from "./data.js";
import { fmtNumber, fmtPlaytime, formatDate, formatReleaseDate, getLang, t } from "./i18n.js";
import { api, errorMessage } from "./api.js";
import { escapeHtml, icon } from "./ui.js";

/* ---------------- Global statistics ---------------- */

const stats = { data: null, error: "", loading: false, metric: "coins", loaded: false, requestId: 0 };

export function initStats() {
  document.querySelectorAll(".chart-metrics [data-metric]").forEach((button) => {
    button.addEventListener("click", () => {
      const metric = ["coins", "rebirths", "accounts"].includes(button.dataset.metric) ? button.dataset.metric : "coins";
      if (stats.metric === metric) return;
      stats.metric = metric;
      document.querySelectorAll(".chart-metrics [data-metric]").forEach((item) => {
        item.classList.toggle("is-active", item === button);
      });
      renderStats();
    });
  });
  const status = document.getElementById("stats-status");
  if (status) {
    status.addEventListener("click", (event) => {
      if (event.target.closest("#stats-retry")) loadStats();
    });
  }
  loadStats();
}

async function loadStats() {
  const id = ++stats.requestId;
  stats.loading = true;
  stats.error = "";
  stats.loadError = "";
  renderStats();
  try {
    const data = await api.stats();
    if (id !== stats.requestId) return;
    stats.data = data;
    stats.loaded = true;
  } catch (error) {
    if (id !== stats.requestId) return;
    stats.data = null;
    stats.error = errorMessage(error);
    stats.loadError = t("stats.loadError");
  } finally {
    if (id === stats.requestId) {
      stats.loading = false;
      renderStats();
    }
  }
}

function updateVersionLabels(version) {
  const clean = String(version || FALLBACK_VERSION).replace(/^v/i, "");
  document.querySelectorAll("[data-version-label]").forEach((node) => {
    node.textContent = t("hero.meta.version", { version: clean });
  });
  const download = document.getElementById("download-version");
  if (download) {
    download.dataset.version = clean;
    download.textContent = t("download.version", { version: clean });
  }
}

function statCard(iconName, labelKey, value, format, extra = "", gold = false) {
  const safeValue = Number(value) || 0;
  const text = format === "playtime" ? fmtPlaytime(safeValue) : fmtNumber(safeValue);
  return `
    <article class="stat-card reveal">
      <span class="stat-icon">${icon(iconName)}</span>
      <div class="stat-label">${escapeHtml(t(labelKey))}</div>
      <div class="stat-value${gold ? " is-gold" : ""}" data-counter="${safeValue}" data-format="${format}">${escapeHtml(format === "count" ? Math.round(safeValue).toLocaleString() : text)}</div>
      ${extra ? `<div class="stat-sub">${escapeHtml(extra)}</div>` : ""}
    </article>
  `;
}

function animateCounters(root) {
  if (!root) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  root.querySelectorAll("[data-counter]").forEach((node) => {
    if (reduce) return;
    const target = Number(node.dataset.counter) || 0;
    const format = node.dataset.format || "number";
    const start = performance.now();
    const duration = 900;
    const render = (value) => {
      node.textContent = format === "count"
        ? Math.round(value).toLocaleString()
        : format === "playtime"
          ? fmtPlaytime(value)
          : fmtNumber(value);
    };
    const tick = (now) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      render(target * eased);
      if (progress < 1) requestAnimationFrame(tick);
      else render(target);
    };
    requestAnimationFrame(tick);
  });
}

function renderStats() {
  const status = document.getElementById("stats-status");
  const grid = document.getElementById("stats-grid");
  const records = document.getElementById("stats-records");
  const chart = document.getElementById("stats-chart");
  const chartNote = document.getElementById("stats-chart-note");
  const updated = document.getElementById("stats-updated");
  if (status) {
    status.className = "status-line";
    if (stats.error) {
      status.classList.add("is-error");
      status.innerHTML = `<span>${escapeHtml(stats.loadError || stats.error)}</span> <button class="btn btn-ghost btn-sm" type="button" id="stats-retry">${escapeHtml(t("common.retry"))}</button>`;
    } else {
      status.textContent = "";
    }
  }
  if (!grid) return;
  if (stats.loading && !stats.data) {
    grid.innerHTML = Array.from({ length: 6 }).map(() => `
      <article class="stat-card"><span class="skeleton" style="width:38px;height:38px;border-radius:10px;margin-bottom:14px"></span><span class="skeleton" style="width:50%;height:12px;margin-bottom:10px"></span><span class="skeleton" style="width:70%;height:24px"></span></article>
    `).join("");
    if (records) records.innerHTML = "";
    if (chart) chart.innerHTML = `<div class="chart-empty"><span class="skeleton" style="width:100%;height:180px"></span></div>`;
    return;
  }
  if (!stats.data) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><strong>${escapeHtml(t("stats.loadError"))}</strong><span>${escapeHtml(stats.error || t("common.networkError"))}</span></div>`;
    if (records) records.innerHTML = "";
    if (chart) chart.innerHTML = "";
    if (chartNote) chartNote.textContent = "";
    if (updated) updated.textContent = "";
    return;
  }
  const data = stats.data;
  const activeText = `${Number(data.active_accounts || 0).toLocaleString()} · ${t("stats.active")}`;
  grid.innerHTML = [
    statCard("user", "stats.accounts", data.accounts, "count", activeText),
    statCard("coin", "stats.coins", data.total_coins, "number", "", true),
    statCard("rebirth", "stats.rebirths", data.total_rebirths, "number"),
    statCard("click", "stats.clicks", data.total_clicks, "number"),
    statCard("calendar", "stats.playtime", data.total_playtime, "playtime"),
    statCard("trophy", "stats.achievements", data.total_achievements, "number"),
  ].join("");
  animateCounters(grid);

  const recordCards = [
    {
      label: t("stats.record.coins"),
      value: fmtNumber(data.records && data.records.coins),
      player: data.records && data.records.top_coins,
    },
    {
      label: t("stats.record.rebirths"),
      value: fmtNumber(data.records && data.records.rebirths),
      player: data.records && data.records.top_rebirths,
    },
  ];
  if (records) {
    records.innerHTML = recordCards.map((item) => `
      <article class="record-card reveal">
        <div class="record-info">
          <div class="record-label">${escapeHtml(item.label)}</div>
          <div class="record-value">${escapeHtml(item.value)}</div>
          <div class="record-player">${item.player ? `<a href="#/player/${encodeURIComponent(item.player.handle)}">${escapeHtml(item.player.name || item.player.handle)}</a>` : escapeHtml(t("common.noData"))}</div>
        </div>
        <span class="record-trophy">${icon("trophy")}</span>
      </article>
    `).join("");
  }
  if (updated) updated.textContent = data.generated ? t("stats.updated", { time: formatDate(data.generated, true) }) : "";
  renderChart(data);
}

function metricValue(row, metric) {
  if (metric === "rebirths") return Number(row.rebirths) || 0;
  if (metric === "accounts") return Number(row.accounts) || 0;
  return Number(row.coins) || 0;
}

function renderChart(data) {
  const area = document.getElementById("stats-chart");
  const note = document.getElementById("stats-chart-note");
  if (!area) return;
  const history = Array.isArray(data.history) ? data.history : [];
  if (history.length < 2) {
    if (note) note.textContent = t("stats.noHistory");
    area.innerHTML = `<div class="chart-empty">${icon("orbit")}<p>${escapeHtml(t("stats.chart.empty"))}</p></div>`;
    return;
  }
  if (note) note.textContent = t("stats.chart.points", { count: history.length });
  const metric = stats.metric;
  const values = history.map((row) => metricValue(row, metric));
  const maxValue = Math.max(...values, 1);
  const width = 820;
  const height = 270;
  const padL = 64;
  const padR = 18;
  const padT = 18;
  const padB = 34;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;
  const points = values.map((value, index) => ({
    x: padL + (index / (values.length - 1)) * plotW,
    y: padT + plotH - (value / maxValue) * plotH,
    value,
    label: String(history[index].day || ""),
  }));
  const line = points.map((point, index) => `${index ? "L" : "M"}${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ");
  const bottom = padT + plotH;
  const fill = `${line} L${points[points.length - 1].x.toFixed(1)},${bottom} L${points[0].x.toFixed(1)},${bottom} Z`;
  const gridLines = [0, 0.25, 0.5, 0.75, 1].map((fraction) => {
    const y = padT + plotH - fraction * plotH;
    const label = metric === "accounts" ? Math.round(maxValue * fraction).toLocaleString() : fmtNumber(maxValue * fraction);
    return `<line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="rgba(255,255,255,0.07)" stroke-width="1"/>
      <text x="${padL - 10}" y="${y + 4}" text-anchor="end" fill="#687186" font-family="IBM Plex Mono, monospace" font-size="10">${escapeHtml(label)}</text>`;
  }).join("");
  const labelIndexes = Array.from(new Set([0, Math.floor((history.length - 1) / 2), history.length - 1]));
  const xLabels = labelIndexes.map((index) => {
    const point = points[index];
    const day = point.label;
    const label = day.length === 8 ? `${day.slice(6, 8)}.${day.slice(4, 6)}` : day;
    return `<text x="${point.x}" y="${height - 10}" text-anchor="${index === 0 ? "start" : index === history.length - 1 ? "end" : "middle"}" fill="#687186" font-family="IBM Plex Mono, monospace" font-size="10">${escapeHtml(label)}</text>`;
  }).join("");
  const dots = points.map((point, index) => {
    const last = index === points.length - 1;
    return `<circle cx="${point.x.toFixed(1)}" cy="${point.y.toFixed(1)}" r="${last ? 5 : 2.5}" fill="${last ? "#ffdc91" : "#e8b85a"}" stroke="#0a0e18" stroke-width="${last ? 2 : 0}"/>`;
  }).join("");
  const lastPoint = points[points.length - 1];
  area.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(t("stats.chart.title"))}">
    <defs>
      <linearGradient id="statsFill" x1="0" x2="0" y1="0" y2="1">
        <stop offset="0%" stop-color="#e8b85a" stop-opacity="0.32"/>
        <stop offset="100%" stop-color="#e8b85a" stop-opacity="0"/>
      </linearGradient>
      <linearGradient id="statsLine" x1="0" x2="1" y1="0" y2="0">
        <stop offset="0%" stop-color="#b07d2c"/>
        <stop offset="100%" stop-color="#ffe3a2"/>
      </linearGradient>
    </defs>
    ${gridLines}
    <path d="${fill}" fill="url(#statsFill)"/>
    <path d="${line}" fill="none" stroke="url(#statsLine)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
    ${dots}
    ${xLabels}
    <text x="${lastPoint.x.toFixed(1)}" y="${Math.max(12, lastPoint.y - 12).toFixed(1)}" text-anchor="end" fill="#ffdc91" font-family="IBM Plex Mono, monospace" font-size="11" font-weight="500">${escapeHtml(metric === "accounts" ? lastPoint.value.toLocaleString() : fmtNumber(lastPoint.value))}</text>
  </svg>`;
}

export function rerenderStats() {
  if (stats.loaded || stats.error || stats.loading) renderStats();
}

/* ---------------- GitHub Releases ---------------- */

const RELEASES_KEY = "aurumfall_releases_v1";
const releases = { items: null, error: "", loading: true };

export function initUpdates() {
  updateVersionLabels(FALLBACK_VERSION);
  let cached = null;
  try {
    const raw = sessionStorage.getItem(RELEASES_KEY);
    if (raw) cached = JSON.parse(raw);
  } catch (error) {
    cached = null;
  }
  if (cached && Array.isArray(cached.items) && Date.now() - Number(cached.at || 0) < 15 * 60 * 1000) {
    releases.items = cached.items;
    releases.loading = false;
    renderReleases();
    return;
  }
  loadReleases().then((items) => {
    if (Array.isArray(items)) {
      releases.items = items;
      try {
        sessionStorage.setItem(RELEASES_KEY, JSON.stringify({ at: Date.now(), items }));
      } catch (error) {
        // cache sesji jest opcjonalny
      }
    }
  });
}

async function loadReleases() {
  releases.loading = true;
  releases.error = "";
  renderReleases();
  try {
    const response = await fetch(RELEASES_API, {
      headers: { Accept: "application/vnd.github+json" },
      cache: "no-store",
    });
    if (!response.ok) throw new Error(`github_${response.status}`);
    const data = await response.json();
    if (!Array.isArray(data)) throw new Error("bad_releases");
    releases.items = data;
    releases.error = "";
    return data;
  } catch (error) {
    releases.error = "load_failed";
    releases.items = null;
    let stale = null;
    try {
      const raw = sessionStorage.getItem(RELEASES_KEY);
      if (raw) stale = JSON.parse(raw);
    } catch (cacheError) {
      stale = null;
    }
    if (stale && Array.isArray(stale.items) && stale.items.length) {
      releases.items = stale.items;
      releases.error = "";
    }
    return null;
  } finally {
    releases.loading = false;
    renderReleases();
  }
}

function looksEnglish(text) {
  const sample = String(text || "");
  if (/[ąćęłńóśźż]/i.test(sample)) return false;
  if (/\b(what's new|what's changed|english)\b/i.test(sample)) return true;
  return /\b(the|and|with|for|from|new|added|fixed|changed|player|game|you|your|this|release)\b/i.test(sample);
}

function releaseTitle(release, lang, version) {
  const name = String((release && release.name) || "").trim();
  if (!name) return `Aurumfall ${version}`;
  if (lang === "pl") return name;
  return looksEnglish(name) ? name : `Aurumfall ${version}`;
}

const EN_HEADING = /^#{2,4}\s+(What's new|What's changed|English)/i;
const PL_HEADING = /^#{2,4}\s+(Co nowego|Zmiany|Polski|Po polsku)/i;

function sectionAfter(lines, start, stopPatterns) {
  let end = lines.length;
  for (let index = start + 1; index < lines.length; index += 1) {
    const line = lines[index].trim();
    if (stopPatterns.some((pattern) => pattern.test(line)) || /^#{1,4}\s+/.test(line)) {
      end = index;
      break;
    }
  }
  return lines.slice(start + 1, end).join("\n").trim();
}

function pickReleaseBody(body, lang) {
  const text = String(body || "").replace(/\r\n/g, "\n").trim();
  if (!text) return "";
  const lines = text.split("\n");
  const enHeading = lines.findIndex((line) => EN_HEADING.test(line.trim()));
  const plHeading = lines.findIndex((line) => PL_HEADING.test(line.trim()));
  let result = text;
  if (enHeading >= 0 || plHeading >= 0) {
    if (lang === "pl" && plHeading >= 0) {
      result = sectionAfter(lines, plHeading, [EN_HEADING]);
    } else if (lang === "en" && enHeading >= 0) {
      result = sectionAfter(lines, enHeading, [PL_HEADING]);
    } else if (lang === "pl" && enHeading > 0) {
      result = lines.slice(0, enHeading).join("\n").trim();
    } else if (plHeading >= 0) {
      result = lang === "en" ? "" : lines.slice(0, plHeading).join("\n").trim();
    }
  } else {
    const parts = text.split(/\n---+\n?/);
    if (parts.length > 1) {
      result = lang === "pl" ? parts[0].trim() : parts.slice(1).join("\n").trim();
    }
  }
  if (lang === "en" && !looksEnglish(result)) return "";
  return result;
}

function formatReleaseBody(raw, lang) {
  let text = pickReleaseBody(raw, lang);
  if (!text) return "";
  const lines = text.split("\n").map((line) => line.trim()).filter((line) => line && !/^-{3,}$/.test(line));
  const paragraphs = [];
  const bullets = [];
  for (const line of lines) {
    if (/^#{1,6}\s+/.test(line)) continue;
    if (/^[-*]\s+/.test(line)) bullets.push(line.replace(/^[-*]\s+/, ""));
    else paragraphs.push(line);
  }
  const groups = { new: [], changed: [], fixed: [] };
  for (const bullet of bullets) {
    const clean = bullet.trim();
    if (!clean) continue;
    if (/(popraw|napraw|fix|fixed|bug|usuni|wyci|naprawiono|crash)/i.test(clean)) groups.fixed.push(clean);
    else if (/(now|new|dodano|dodane|dodaj|poradnik|historia|statystyk|przycisk|narz|skal|losow|szybk|jedna|trzy|kafel|profil|podglad|filtry|rozbicie|guide|added|add\b)/i.test(clean)) groups.new.push(clean);
    else groups.changed.push(clean);
  }
  const parts = [];
  if (paragraphs.length) parts.push(paragraphs.map((p) => `<p>${escapeHtml(p)}</p>`).join(""));
  const categoryLabels = { new: "updates.new", changed: "updates.changed", fixed: "updates.fixed" };
  const categoryClass = { new: "", changed: " is-changed", fixed: " is-fixed" };
  for (const key of ["new", "changed", "fixed"]) {
    if (!groups[key].length) continue;
    parts.push(`<div class="release-cat"><div class="release-cat-title${categoryClass[key]}">${escapeHtml(t(categoryLabels[key]))}</div><ul>${groups[key].map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul></div>`);
  }
  return parts.join("");
}

function safeGithubUrl(value) {
  return typeof value === "string" && value.startsWith("https://github.com/") ? value : RELEASES_URL;
}

function publishedTime(release) {
  const value = Date.parse(String((release && release.published_at) || ""));
  return Number.isFinite(value) ? value : 0;
}

function releaseVersion(release) {
  const source = `${(release && release.name) || ""} ${(release && release.tag_name) || ""}`;
  const match = source.match(/(\d+\.\d+(?:\.\d+)?)/);
  if (match) return match[1];
  return String((release && release.tag_name) || FALLBACK_VERSION).replace(/^v/i, "");
}

function releaseInstallerUrl(release) {
  const assets = release && Array.isArray(release.assets) ? release.assets : [];
  const setup = assets.find((asset) => asset && asset.name === "Aurumfall-Setup.exe" && typeof asset.browser_download_url === "string" && asset.browser_download_url.startsWith("https://github.com/"));
  return setup ? setup.browser_download_url : DOWNLOAD_URL;
}

function renderReleases() {
  const featured = document.getElementById("featured-release");
  const list = document.getElementById("releases-list");
  if (!featured || !list) return;
  if (releases.loading) {
    featured.innerHTML = `<div class="release-feature"><div class="release-main"><span class="skeleton" style="width:100px;height:18px;margin-bottom:16px"></span><span class="skeleton" style="width:55%;height:34px;margin-bottom:12px"></span><span class="skeleton" style="width:70%;height:12px;margin-bottom:20px"></span><span class="skeleton" style="width:100%;height:13px;margin-bottom:8px"></span><span class="skeleton" style="width:92%;height:13px;margin-bottom:8px"></span><span class="skeleton" style="width:70%;height:13px"></span></div></div>`;
    list.innerHTML = "";
    return;
  }
  const items = Array.isArray(releases.items) ? releases.items : [];
  if (releases.error || !items.length) {
    featured.innerHTML = `<div class="release-fallback">${icon("github")}<p>${escapeHtml(releases.error ? t("updates.fallback") : t("updates.empty"))}</p><a class="btn btn-ghost" href="${RELEASES_URL}" target="_blank" rel="noopener">${escapeHtml(t("updates.openGithub"))}</a></div>`;
    list.innerHTML = "";
    updateVersionLabels(FALLBACK_VERSION);
    return;
  }
  const lang = getLang();
  const sorted = items.slice().sort((a, b) => publishedTime(b) - publishedTime(a));
  const latest = sorted[0];
  const version = releaseVersion(latest);
  updateVersionLabels(version);
  const bodyHtml = formatReleaseBody(latest.body, lang);
  featured.innerHTML = `
    <div class="release-feature">
      <div class="release-main">
        <span class="release-tag">${icon("sparkle")} ${escapeHtml(t("updates.latest"))} · ${escapeHtml(version)}</span>
        <h3 class="release-version">${escapeHtml(releaseTitle(latest, lang, version))}</h3>
        <p class="release-date">${escapeHtml(t("updates.published", { date: formatReleaseDate(latest.published_at) }))}</p>
        <div class="release-body">${bodyHtml || `<p>${escapeHtml(t("updates.notesUnavailable"))}</p>`}</div>
      </div>
    </div>`;
  list.innerHTML = sorted.slice(1).map((release) => {
    const relVersion = releaseVersion(release);
    const relBody = formatReleaseBody(release.body, lang);
    const relUrl = safeGithubUrl(release.html_url);
    return `
      <details class="release-item">
        <summary>
          <span class="release-item-title">${escapeHtml(releaseTitle(release, lang, relVersion))} <span>v${escapeHtml(relVersion)}</span></span>
          <span class="release-item-title"><span>${escapeHtml(formatReleaseDate(release.published_at))}</span></span>
        </summary>
        <div class="release-item-body">
          ${relBody || `<p>${escapeHtml(t("updates.notesUnavailable"))}</p>`}
          <div class="release-actions">
            <a class="btn btn-ghost btn-sm" href="${escapeHtml(releaseInstallerUrl(release))}">${icon("download")}<span>${escapeHtml(t("updates.download"))}</span></a>
            <a class="btn btn-ghost btn-sm" href="${escapeHtml(relUrl)}" target="_blank" rel="noopener">${icon("external")}<span>${escapeHtml(t("updates.viewGithub"))}</span></a>
          </div>
        </div>
      </details>`;
  }).join("");
}

export function rerenderUpdates() {
  updateVersionLabels(FALLBACK_VERSION);
  if (!releases.loading) renderReleases();
}
