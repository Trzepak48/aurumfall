import { ACHIEVEMENTS, GALLERY, MECHANICS, WORLDS } from "./data.js";
import { fmtDuration, fmtNumber, formatDate, pick, t } from "./i18n.js";
import { api, errorMessage } from "./api.js";
import { avatarSrc, badgeHtml, debounce, escapeHtml, icon, safeLook } from "./ui.js";

const WORLD_COLORS = {
  earth: "#4b8fd0", moon: "#cfd8ea", mars: "#e2703a", saturn: "#e8c58e",
  galaxy: "#b28cff", nebula: "#61d8c4", quasar: "#8fb6ff", void: "#7ff0a8",
  singularity: "#ffd479", dream: "#b9a7ff", aurum: "#f5c542",
  venus: "#f0c986", jupiter: "#e8b98a", mercury: "#c9c2b8", uranus: "#8fe3e0",
  neptune: "#6a8cff", pluto: "#d8c9b0", pulsar: "#ffe08a", supernova: "#ff9a5c",
  blackstar: "#8a7cff", timedim: "#7fd0ff", lightdim: "#ffffff",
  darkdim: "#9a7aff", forgotten: "#9a8aaa", infinity: "#f4c95d",
};

export function worldName(id) {
  const world = WORLDS.find((item) => item.id === id);
  return world ? pick(world.name) : id;
}

export function renderStaticSections() {
  renderGallery();
  renderMechanics();
  renderWorlds();
  renderFaq();
  const rights = document.getElementById("footer-rights");
  if (rights) rights.textContent = t("footer.rights", { year: new Date().getFullYear() });
}

function renderGallery() {
  const root = document.getElementById("gallery-grid");
  if (!root) return;
  root.innerHTML = GALLERY.map((item, index) => `
    <button class="gallery-item reveal" type="button" data-gallery-index="${index}" aria-label="${escapeHtml(pick(item.alt))}">
      <img src="./${pick(item.src)}" alt="${escapeHtml(pick(item.alt))}" loading="lazy" decoding="async" width="1600" height="900">
      <span class="gallery-caption">${escapeHtml(t(`gameplay.gallery.${item.key}`))}</span>
    </button>
  `).join("");
}

function renderMechanics() {
  const root = document.getElementById("mechanics-grid");
  if (!root) return;
  root.innerHTML = MECHANICS.map((item) => `
    <article class="mechanic-card reveal">
      <span class="mechanic-icon">${icon(item.icon)}</span>
      <h4>${escapeHtml(t(`mech.${item.key}.name`))}</h4>
      <p>${escapeHtml(t(`mech.${item.key}.desc`))}</p>
    </article>
  `).join("");
}

function worldCategory(id) {
  const index = WORLDS.findIndex((item) => item.id === id);
  if (index < 0 || index < 11) return "classic";
  if (index >= 11 && index <= 16) return "planets";
  return "beyond";
}

function applyWorldFilter() {
  const root = document.getElementById("worlds-grid");
  if (!root) return;
  const query = (document.getElementById("worlds-search")?.value || "").trim().toLowerCase();
  const active = document.querySelector(".worlds-filters .chip-btn.is-active");
  const filter = active ? active.dataset.worldFilter : "all";
  let shown = 0;
  root.querySelectorAll(".world-card").forEach((card) => {
    const id = card.dataset.worldId || "";
    const name = (card.dataset.worldName || "").toLowerCase();
    const okFilter = filter === "all" || worldCategory(id) === filter;
    const okQuery = !query || name.includes(query);
    const visible = okFilter && okQuery;
    card.hidden = !visible;
    if (visible) shown += 1;
  });
  const empty = document.getElementById("worlds-empty");
  if (empty) empty.hidden = shown > 0;
}

function renderWorlds() {
  const root = document.getElementById("worlds-grid");
  if (!root) return;
  root.innerHTML = WORLDS.map((world, index) => {
    const color = WORLD_COLORS[world.id] || "#e8b85a";
    const reqParts = [];
    if (world.cost > 0) reqParts.push(t("worlds.cost", { value: fmtNumber(world.cost) }));
    if (world.rebirths > 0) reqParts.push(t("worlds.rebirthReq", { value: world.rebirths }));
    const requirements = reqParts.length ? reqParts.join(" · ") : t("worlds.noReq");
    const featured = world.featured
      ? `<span class="world-featured-tag">${escapeHtml(t("worlds.featured"))}</span>`
      : "";
    const aurumClass = world.id === "aurum" ? " is-aurum" : "";
    const plainName = `${pick(world.name)} ${world.name.en} ${world.name.pl}`;
    return `
      <article class="world-card reveal${world.featured || world.id === "aurum" ? " is-featured" : ""}${aurumClass}" data-world-id="${world.id}" data-world-name="${escapeHtml(plainName)}" style="--world-color:${color}">
        <span class="world-index">${String(index + 1).padStart(2, "0")}</span>
        <div class="world-art">
          <img src="./assets/img/planet_${world.id}.png" alt="${escapeHtml(pick(world.name))}" loading="lazy" decoding="async" width="800" height="800">
        </div>
        <div class="world-info">
          <h4 class="world-name">${escapeHtml(pick(world.name))}${featured}</h4>
          <p class="world-desc">${escapeHtml(pick(world.desc))}</p>
          <div class="world-meta">
            <span class="world-mult">${escapeHtml(t("worlds.multiplier", { value: world.mult }))}</span>
            <span class="world-req">${escapeHtml(requirements)}</span>
          </div>
        </div>
      </article>
    `;
  }).join("");
  const search = document.getElementById("worlds-search");
  if (search && !search.dataset.bound) {
    search.dataset.bound = "1";
    search.addEventListener("input", applyWorldFilter);
    document.querySelectorAll(".worlds-filters .chip-btn").forEach((button) => {
      button.addEventListener("click", () => {
        document.querySelectorAll(".worlds-filters .chip-btn").forEach((item) => {
          item.classList.toggle("is-active", item === button);
          item.setAttribute("aria-pressed", item === button ? "true" : "false");
        });
        applyWorldFilter();
      });
    });
  }
  applyWorldFilter();
}

function renderFaq() {
  const root = document.getElementById("faq-list");
  if (!root) return;
  let html = "";
  for (let i = 1; ; i++) {
    const key = `faq.q${i}`;
    const question = t(key);
    if (question === key) break;
    const answerKey = `faq.a${i}`;
    const answer = t(answerKey);
    html += `
      <details class="faq-item reveal">
        <summary>${escapeHtml(question)}</summary>
        <div class="faq-answer">${escapeHtml(answer === answerKey ? "" : answer)}</div>
      </details>
    `;
  }
  root.innerHTML = html;
}

/* ---------------- Leaderboard ---------------- */

const board = {
  sort: "coins",
  query: "",
  data: null,
  error: "",
  loading: false,
  requestId: 0,
  loaded: false,
};

export function initLeaderboard() {
  const tabs = document.querySelectorAll(".lb-tabs [data-sort]");
  tabs.forEach((button) => {
    button.addEventListener("click", () => {
      const sort = button.dataset.sort === "rebirths" ? "rebirths" : "coins";
      if (board.sort === sort) return;
      board.sort = sort;
      tabs.forEach((item) => {
        const active = item === button;
        item.classList.toggle("is-active", active);
        item.setAttribute("aria-selected", active ? "true" : "false");
      });
      loadLeaderboard();
    });
  });
  const input = document.getElementById("lb-search");
  const clear = document.getElementById("lb-search-clear");
  const onSearch = debounce(() => {
    board.query = input ? input.value.trim() : "";
    if (clear) clear.hidden = !board.query;
    loadLeaderboard();
  }, 340);
  if (input) {
    input.addEventListener("input", onSearch);
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        board.query = input.value.trim();
        loadLeaderboard();
      }
    });
  }
  if (clear) {
    clear.addEventListener("click", () => {
      if (input) input.value = "";
      clear.hidden = true;
      board.query = "";
      loadLeaderboard();
      if (input) input.focus();
    });
  }
  const status = document.getElementById("lb-status");
  if (status) {
    status.addEventListener("click", (event) => {
      if (event.target.closest("#lb-retry")) loadLeaderboard();
    });
  }
  loadLeaderboard();
}

async function loadLeaderboard() {
  board.loading = true;
  board.error = "";
  const id = ++board.requestId;
  renderLeaderboard();
  try {
    const data = await api.leaderboard(board.sort, board.query);
    if (id !== board.requestId) return;
    board.data = data;
    board.loaded = true;
  } catch (error) {
    if (id !== board.requestId) return;
    board.error = errorMessage(error);
    board.data = null;
  } finally {
    if (id === board.requestId) {
      board.loading = false;
      renderLeaderboard();
    }
  }
}

function renderLeaderboard() {
  const status = document.getElementById("lb-status");
  const podium = document.getElementById("lb-podium");
  const body = document.getElementById("lb-body");
  const footer = document.getElementById("lb-footer");
  const updated = document.getElementById("lb-updated");
  const searchResult = document.getElementById("lb-search-result");
  const data = board.data;
  const sort = board.sort;
  const primaryKey = sort === "rebirths" ? "rebirths" : "coins";

  if (searchResult) {
    if (board.query && data && data.me) {
      const me = data.me;
      const rank = me.rank ? `#${me.rank}` : t("leaderboard.notRanked");
      searchResult.hidden = false;
      searchResult.innerHTML = `
        <span><strong>${escapeHtml(me.name || me.handle)}</strong> · ${escapeHtml(rank)} · ${escapeHtml(fmtNumber(me[primaryKey]))} ${escapeHtml(t(primaryKey === "rebirths" ? "leaderboard.table.rebirths" : "leaderboard.table.coins").toLowerCase())}</span>
        <a href="#/player/${encodeURIComponent(me.handle)}">${escapeHtml(t("leaderboard.openProfile"))} →</a>`;
    } else if (board.query && data && !data.me && !board.loading) {
      searchResult.hidden = false;
      searchResult.innerHTML = `<span>${escapeHtml(t("leaderboard.empty"))}</span>`;
    } else {
      searchResult.hidden = true;
      searchResult.innerHTML = "";
    }
  }

  if (status) {
    status.className = "status-line";
    if (board.error) {
      status.classList.add("is-error");
      status.innerHTML = `<span>${escapeHtml(board.error)}</span> <button class="btn btn-ghost btn-sm" type="button" id="lb-retry">${escapeHtml(t("common.retry"))}</button>`;
    } else {
      status.textContent = "";
    }
  }
  if (updated) updated.textContent = data && data.generated ? t("leaderboard.updated", { time: formatDate(data.generated, true) }) : "";
  if (footer) {
    footer.textContent = data ? t("leaderboard.total", { count: Number(data.total || 0).toLocaleString() }) : "";
  }

  if (board.loading && !data) {
    if (podium) {
      podium.innerHTML = ["second", "first", "third"].map((position) => `
        <div class="podium-card is-${position}">
          <span class="skeleton" style="width:40px;height:40px;border-radius:50%;margin-bottom:14px"></span>
          <span class="skeleton" style="width:88px;height:88px;border-radius:50%;margin-bottom:12px"></span>
          <span class="skeleton" style="width:56%;height:16px;margin-bottom:8px"></span>
          <span class="skeleton" style="width:40%;height:12px"></span>
        </div>
      `).join("");
    }
    if (body) {
      body.innerHTML = Array.from({ length: 8 }).map(() => `
        <tr class="skeleton-row">
          <td><span class="skeleton" style="width:30px"></span></td>
          <td><span class="skeleton" style="width:170px"></span></td>
          <td><span class="skeleton" style="width:80px;margin-left:auto"></span></td>
          <td><span class="skeleton" style="width:50px;margin-left:auto"></span></td>
          <td><span class="skeleton" style="width:60px"></span></td>
        </tr>
      `).join("");
    }
    return;
  }

  if (!data) {
    if (podium) podium.innerHTML = "";
    if (body) body.innerHTML = `<tr><td colspan="5"><div class="empty-state">${escapeHtml(board.error || t("common.noData"))}</div></td></tr>`;
    return;
  }

  const players = Array.isArray(data.players) ? data.players : [];
  const meHandle = data.me && data.me.handle ? data.me.handle : "";
  if (podium) renderPodium(podium, players, primaryKey);
  if (body) {
    if (!players.length) {
      body.innerHTML = `<tr><td colspan="5"><div class="empty-state"><strong>${escapeHtml(t("leaderboard.noPlayers"))}</strong></div></td></tr>`;
    } else {
      body.innerHTML = players.map((player) => {
        const safe = safeLook(player.look);
        const handle = String(player.handle || "");
        const display = String(player.name || handle);
        const isMe = handle && handle === meHandle ? " is-me" : "";
        return `
          <tr class="${isMe.trim()}">
            <td><span class="lb-rank${player.rank <= 3 ? " is-top" : ""}">#${Number(player.rank) || 0}</span></td>
            <td>
              <span class="lb-player">
                <img class="lb-avatar" src="${avatarSrc(safe)}" alt="" loading="lazy" width="34" height="34">
                <span class="lb-player-text">
                  <a class="lb-player-name" href="#/player/${encodeURIComponent(handle)}">${escapeHtml(display)}</a>
                  <span class="lb-player-handle">@${escapeHtml(handle)}</span>
                </span>
              </span>
            </td>
            <td><span class="lb-value${primaryKey === "coins" ? " is-primary" : ""}">${escapeHtml(fmtNumber(player.coins))}</span></td>
            <td><span class="lb-value${primaryKey === "rebirths" ? " is-primary" : ""}">${escapeHtml(fmtNumber(player.rebirths))}</span></td>
            <td>${badgeHtml(player.badges)}</td>
          </tr>
        `;
      }).join("");
    }
  }
}

function renderPodium(root, players, primaryKey) {
  const top = players.slice(0, 3);
  if (!top.length) {
    root.innerHTML = "";
    return;
  }
  const order = [
    { player: top[1], cls: "second", rank: 2 },
    { player: top[0], cls: "first", rank: 1 },
    { player: top[2], cls: "third", rank: 3 },
  ].filter((item) => item.player);
  root.innerHTML = order.map(({ player, cls, rank }) => {
    const handle = String(player.handle || "");
    const display = String(player.name || handle);
    const value = primaryKey === "coins" ? player.coins : player.rebirths;
    const label = t(primaryKey === "coins" ? "leaderboard.table.coins" : "leaderboard.table.rebirths");
    return `
      <article class="podium-card is-${cls} reveal is-visible">
        ${cls === "first" ? `<span class="podium-crown">${icon("trophy")}</span>` : ""}
        <span class="podium-rank">${rank}</span>
        <a class="podium-avatar" href="#/player/${encodeURIComponent(handle)}" aria-label="${escapeHtml(display)}">
          <img src="${avatarSrc(player.look)}" alt="" loading="lazy" width="100" height="100">
        </a>
        <h4 class="podium-name"><a href="#/player/${encodeURIComponent(handle)}">${escapeHtml(display)}</a></h4>
        <span class="podium-handle">@${escapeHtml(handle)}</span>
        <span class="podium-value">${escapeHtml(fmtNumber(value))}</span>
        <span class="podium-value-label">${escapeHtml(label)}</span>
        <div class="podium-badges">${badgeHtml(player.badges)}</div>
      </article>
    `;
  }).join("");
}

export function rerenderStaticAndBoard() {
  renderStaticSections();
  if (board.loaded || board.error) renderLeaderboard();
  else if (board.loading) renderLeaderboard();
  renderEventsFromCache();
}

/* ---------------- Events ---------------- */

let eventsCache = null;
let eventsError = "";
let eventsTimer = 0;

export async function initEvents() {
  try {
    const data = await api.events();
    eventsCache = Array.isArray(data.events) ? data.events : [];
    eventsError = "";
  } catch (error) {
    eventsError = errorMessage(error);
    eventsCache = null;
  }
  renderEventsFromCache();
  if (eventsTimer) clearInterval(eventsTimer);
  eventsTimer = setInterval(renderEventsFromCache, 30000);
}

function renderEventsFromCache() {
  const root = document.getElementById("events-list");
  if (!root) return;
  if (eventsError) {
    root.innerHTML = `<p class="muted">${escapeHtml(t("community.eventsError"))}</p>`;
    return;
  }
  if (!eventsCache) {
    root.innerHTML = `<p class="muted">${escapeHtml(t("common.loading"))}</p>`;
    return;
  }
  if (!eventsCache.length) {
    root.innerHTML = `<p class="muted">${escapeHtml(t("community.noEvents"))}</p>`;
    return;
  }
  const now = Math.floor(Date.now() / 1000);
  root.innerHTML = eventsCache.map((event) => {
    let title = "";
    let desc = "";
    if (event.kind === "weekend") {
      title = t("event.weekend");
      desc = t("event.weekend.desc");
    } else if (event.kind === "boss") {
      title = t("event.boss");
      desc = t("event.boss.desc", { world: worldName(event.world) });
    } else if (event.kind === "quest") {
      title = t("event.quest");
      const mapKey = `event.quest.${event.stat}`;
      const translated = mapKey === "event.quest.clicks" || event.stat === "clicks"
        ? t("event.quest.weekend_click")
        : event.stat === "purchases"
          ? t("event.quest.weekend_buy")
          : event.stat === "golden"
            ? t("event.quest.weekend_golden")
            : String(event.desc || "");
      desc = translated;
    } else {
      title = String(event.name || event.kind || "");
      desc = String(event.desc || "");
    }
    const remaining = Math.max(0, Number(event.ends_at || 0) - now);
    const pill = remaining > 0
      ? `${escapeHtml(t("event.ends", { time: fmtDuration(remaining) }))}`
      : escapeHtml(t("event.active"));
    return `
      <div class="event-item">
        <div><strong>${escapeHtml(title)}</strong><span>${escapeHtml(desc)}</span></div>
        <span class="event-pill">${pill}</span>
      </div>
    `;
  }).join("");
}
