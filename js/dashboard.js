import { ACHIEVEMENTS, WORLDS } from "./data.js";
import { fmtNumber, fmtPlaytime, formatDate, getLang, pick, t } from "./i18n.js";
import {
  api, clearSession, cosmeticImageUrl, errorMessage, getAccount, hasSession, normalizeHandle,
  updateAccountDisplay, updateAccountLook,
} from "./api.js";
import { updateAccountUI } from "./auth.js";
import {
  avatarSrc, badgeHtml, copyText, escapeHtml, icon, modalHeader, openModal, safeLook, toast,
} from "./ui.js";

const NAME_RE = /^[\p{L}\p{N}][\p{L}\p{N}._-]*$/u;
const LOOK_LAYERS = ["bg", "aura", "avatar", "pet", "held", "overlay"];

function cosmeticLayerHtml(look) {
  return LOOK_LAYERS.map((kind) => {
    const id = kind === "avatar" ? look.avatar || "explorer" : look[kind];
    const src = cosmeticImageUrl(kind, id);
    if (!src) return "";
    return `<img class="cos-layer cos-layer-${kind}" src="${escapeHtml(src)}" alt="" width="192" height="192" loading="lazy">`;
  }).join("");
}

function cosmeticAllowed(item, ownedSet, badges) {
  if (!ownedSet.has(item.id)) return false;
  return !item.badge || badges.includes(item.badge);
}

function initAppearanceEditor(container, state) {
  const editor = container.querySelector("[data-cos-editor]");
  if (!editor) return;
  if (!state.save) {
    editor.innerHTML = `<p class="muted" style="font-size:.82rem;margin:0">${escapeHtml(t("dashboard.cosmeticNoSave"))}</p>`;
    return;
  }
  if (!state.catalog || !Array.isArray(state.catalog.groups) || !state.catalog.groups.length) {
    editor.innerHTML = `<p class="muted" style="font-size:.82rem;margin:0">${escapeHtml(t("dashboard.cosmeticLoadErr"))}</p>`;
    return;
  }
  const lang = getLang() === "en" ? "en" : "pl";
  const ownedSet = state.ownedSet;
  const badges = state.badges;
  let draft = safeLook(state.look);
  let savedKey = JSON.stringify(draft);
  let tab = state.catalog.groups[0].kind;
  let busy = false;
  let errorText = "";

  const paint = () => {
    const group = state.catalog.groups.find((entry) => entry.kind === tab) || state.catalog.groups[0];
    const tabs = state.catalog.groups.map((entry) => {
      const label = lang === "en" ? entry.label_en : entry.label_pl;
      return `<button class="cos-tab${entry.kind === group.kind ? " is-active" : ""}" type="button" role="tab" aria-selected="${entry.kind === group.kind ? "true" : "false"}" data-cos-tab="${escapeHtml(entry.kind)}">${escapeHtml(label)}</button>`;
    }).join("");
    const isLimited = group.kind === "limited";
    const itemButton = (item, kind) => {
      if (!kind || !item) return "";
      const allowed = cosmeticAllowed(item, ownedSet, badges);
      const selected = draft[kind] === item.id;
      const name = lang === "en" ? item.en : item.pl;
      const price = !allowed && item.price > 0 ? `<span class="cos-price">${escapeHtml(String(item.price))} ✦</span>` : "";
      const lockedTitle = item.badge && !badges.includes(item.badge)
        ? t("dashboard.cosmeticLimitedLocked")
        : t("dashboard.cosmeticLocked");
      return `<button class="cos-item${selected ? " is-selected" : ""}${allowed ? "" : " is-locked"}" type="button" data-cos-pick="${escapeHtml(item.id)}" data-cos-kind="${escapeHtml(kind)}"${allowed ? "" : ` disabled title="${escapeHtml(lockedTitle)}"`}>
        <img src="${escapeHtml(cosmeticImageUrl(kind, item.id))}" alt="" width="48" height="48" loading="lazy">
        <span class="cos-name">${escapeHtml(name)}</span>
        ${price}
      </button>`;
    };
    let gridHtml = "";
    if (isLimited) {
      const events = Array.isArray(group.events) ? group.events : [];
      gridHtml = events.map((event) => {
        const heading = lang === "en" ? (event.label_en || event.label_pl) : event.label_pl;
        const buttons = (event.items || []).map((item) => itemButton(item, item.kind)).join("");
        return `<div class="cos-event">
          <h4 class="cos-event-title">${escapeHtml(heading)}</h4>
          <div class="cos-grid">${buttons}</div>
        </div>`;
      }).join("");
    } else {
      const none = group.kind === "avatar" ? "" : `<button class="cos-item${draft[group.kind] === "" ? " is-selected" : ""}" type="button" data-cos-pick="" data-cos-kind="${escapeHtml(group.kind)}">
        <span class="cos-thumb-none">${icon("close")}</span>
        <span class="cos-name">${escapeHtml(t("dashboard.cosmeticNone"))}</span>
      </button>`;
      const items = (group.items || []).map((item) => itemButton(item, group.kind)).join("");
      gridHtml = `<div class="cos-grid">${none}${items}</div>`;
    }
    const hint = isLimited ? `<p class="cos-hint">${escapeHtml(t("dashboard.cosmeticLimitedHint"))}</p>` : "";
    const changed = JSON.stringify(draft) !== savedKey;
    editor.innerHTML = `
      <div class="cos-editor">
        <div class="cos-preview" role="img" aria-label="${escapeHtml(t("dashboard.cosmeticPreview"))}">${cosmeticLayerHtml(draft)}</div>
        <div class="cos-controls">
          <div class="cos-tabs" role="tablist" aria-label="${escapeHtml(t("dashboard.appearance"))}">${tabs}</div>
          ${hint}
          ${gridHtml}
          <div class="dash-actions" style="margin-top:12px">
            <button class="btn btn-gold btn-sm" type="button" data-cos-save${changed && !busy ? "" : " disabled"}>${escapeHtml(t("dashboard.cosmeticSave"))}</button>
          </div>
          <p class="form-error" data-cos-error role="alert"${errorText ? "" : " hidden"}>${escapeHtml(errorText)}</p>
        </div>
      </div>`;
  };

  editor.addEventListener("click", async (event) => {
    const tabButton = event.target.closest("[data-cos-tab]");
    if (tabButton) {
      tab = tabButton.dataset.cosTab;
      errorText = "";
      paint();
      return;
    }
    const pick = event.target.closest("[data-cos-pick]");
    if (pick && !pick.disabled) {
      const kind = pick.dataset.cosKind;
      if (kind && kind in draft) {
        draft = { ...draft, [kind]: pick.dataset.cosPick || (kind === "avatar" ? "explorer" : "") };
        errorText = "";
        paint();
      }
      return;
    }
    const save = event.target.closest("[data-cos-save]");
    if (save && !save.disabled && !busy) {
      busy = true;
      errorText = "";
      paint();
      try {
        const result = await api.setLook(draft);
        draft = safeLook(result && result.look ? result.look : draft);
        savedKey = JSON.stringify(draft);
        updateAccountLook(draft);
        updateAccountUI();
        toast(t("dashboard.cosmeticSaved"));
      } catch (error) {
        if (error && error.status === 401) {
          clearSession();
          document.dispatchEvent(new CustomEvent("aurumfall:session-changed", { detail: { loggedIn: false } }));
          return;
        }
        const message = error instanceof Error && error.code === "no_save" ? t("dashboard.cosmeticNoSave") : errorMessage(error);
        errorText = message;
        toast(message, true);
      } finally {
        busy = false;
        paint();
      }
    }
  });

  paint();
}

function initNicknameForm(container, display) {
  const form = container.querySelector("[data-name-form]");
  if (!form) return;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = form.querySelector("[name=display]");
    const errorNode = form.querySelector("[data-name-error]");
    const button = form.querySelector('button[type="submit"]');
    const value = input ? input.value.trim() : "";
    const clean = normalizeHandle(value);
    const fail = (message) => {
      if (errorNode) {
        errorNode.textContent = message;
        errorNode.hidden = false;
      }
      toast(message, true);
    };
    if (clean.length < 3 || clean.length > 20 || !NAME_RE.test(clean)) {
      fail(t("auth.invalidName"));
      return;
    }
    if (value === display) {
      fail(t("dashboard.nameSame"));
      return;
    }
    if (button) button.disabled = true;
    if (errorNode) errorNode.hidden = true;
    try {
      const result = await api.setName(value);
      updateAccountDisplay(result && result.name ? result.name : value);
      updateAccountUI();
      toast(t("dashboard.nameSaved"));
      renderDashboardPage(container);
    } catch (error) {
      if (error && error.status === 401) {
        clearSession();
        document.dispatchEvent(new CustomEvent("aurumfall:session-changed", { detail: { loggedIn: false } }));
        return;
      }
      fail(errorMessage(error));
      if (button) button.disabled = false;
    }
  });
}

function showLoginRequired(container) {
  container.innerHTML = `
    <div class="subpage-inner">
      <div class="panel-card empty-state">
        <span class="stat-icon" style="margin:0 auto 14px">${icon("user")}</span>
        <strong>${escapeHtml(t("dashboard.loginRequired"))}</strong>
        <div style="margin-top:16px"><button class="btn btn-gold" type="button" data-open-login>${escapeHtml(t("dashboard.loginBtn"))}</button></div>
      </div>
    </div>`;
  const button = container.querySelector("[data-open-login]");
  if (button) {
    button.addEventListener("click", () => {
      document.dispatchEvent(new CustomEvent("aurumfall:open-login"));
    });
  }
}

function showDashboardError(container, message) {
  container.innerHTML = `
    <div class="subpage-inner">
      <div class="panel-card empty-state">
        <strong>${escapeHtml(t("dashboard.errLoad"))}</strong>
        <span>${escapeHtml(message)}</span>
        <div style="margin-top:16px"><button class="btn btn-ghost" type="button" data-dash-retry>${escapeHtml(t("common.retry"))}</button></div>
      </div>
    </div>`;
  const button = container.querySelector("[data-dash-retry]");
  if (button) button.addEventListener("click", () => renderDashboardPage(container));
}

function rankLabel(rank) {
  const value = Number(rank) || 0;
  if (!value) return t("dashboard.outsideTop");
  return `#${value}`;
}

function achievementHtml(unlockedSet) {
  return ACHIEVEMENTS.map((achievement) => {
    const unlocked = unlockedSet.has(achievement.id);
    return `<div class="ach-card rarity-${achievement.rarity}${unlocked ? " is-unlocked" : ""}">
      <span class="ach-icon">${icon(unlocked ? "check" : "star")}</span>
      <div>
        <strong>${escapeHtml(pick(achievement.name))}</strong>
        <small>${escapeHtml(pick(achievement.desc))}</small>
        <span class="ach-rarity">${escapeHtml(t(`rarity.${achievement.rarity}`))}</span>
      </div>
    </div>`;
  }).join("");
}

function showNewRecoveryModal(code) {
  const modal = openModal(`
    <div class="recovery-box">
      ${modalHeader(t("auth.recoveryNewTitle"))}
      <div class="recovery-icon">${icon("shield")}</div>
      <p class="recovery-desc">${escapeHtml(t("auth.recoveryNewDesc"))}</p>
      <div class="recovery-code" id="dashboard-recovery-code">${escapeHtml(code)}</div>
      <p class="recovery-warning">${escapeHtml(t("auth.recoveryWarning"))}</p>
      <div class="modal-actions">
        <button class="btn btn-ghost" type="button" data-copy-dash-recovery>${icon("copy")}<span>${escapeHtml(t("auth.recoveryCopy"))}</span></button>
        <button class="btn btn-gold" type="button" data-modal-close>${escapeHtml(t("auth.recoverySaved"))}</button>
      </div>
    </div>`);
  if (!modal) return;
  const copy = modal.querySelector("[data-copy-dash-recovery]");
  if (copy) {
    copy.addEventListener("click", async () => {
      const ok = await copyText(code);
      toast(ok ? t("common.copied") : t("common.error"), !ok);
    });
  }
}

export async function renderDashboardPage(container) {
  if (!hasSession()) {
    showLoginRequired(container);
    return;
  }
  container.innerHTML = `<div class="subpage-inner"><div class="subpage-loading"><span class="spinner"></span><span>${escapeHtml(t("dashboard.loading"))}</span></div></div>`;
  let saveResponse;
  try {
    saveResponse = await api.getSave();
  } catch (error) {
    if (error && error.status === 401) {
      clearSession();
      document.dispatchEvent(new CustomEvent("aurumfall:session-changed"));
      showLoginRequired(container);
      toast(t("auth.sessionExpired"), true);
      return;
    }
    showDashboardError(container, errorMessage(error));
    return;
  }
  const account = getAccount() || { display: saveResponse.name || "", handle: normalizeHandle(saveResponse.name || "") };
  const handle = account.handle || normalizeHandle(account.display || saveResponse.name || "");
  const [profileResult, coinsResult, rebirthsResult, catalogResult] = await Promise.allSettled([
    handle ? api.profile(handle) : Promise.reject(new Error("no_handle")),
    handle ? api.leaderboard("coins", handle) : Promise.reject(new Error("no_handle")),
    handle ? api.leaderboard("rebirths", handle) : Promise.reject(new Error("no_handle")),
    api.cosmetics(),
  ]);
  const profile = profileResult.status === "fulfilled" ? profileResult.value : null;
  const catalog = catalogResult.status === "fulfilled" ? catalogResult.value : null;
  const coinRank = coinsResult.status === "fulfilled" && coinsResult.value.me ? coinsResult.value.me.rank : 0;
  const rebirthRank = rebirthsResult.status === "fulfilled" && rebirthsResult.value.me ? rebirthsResult.value.me.rank : 0;
  const save = saveResponse.save && typeof saveResponse.save === "object" ? saveResponse.save : null;
  const look = safeLook((save && save.look) || (profile && profile.look));
  const achievements = Array.isArray(save && save.achievements)
    ? save.achievements
    : Array.isArray(profile && profile.achievement_ids)
      ? profile.achievement_ids
      : [];
  const unlockedSet = new Set(achievements);
  const worlds = Array.isArray(save && save.worlds)
    ? save.worlds
    : Array.isArray(profile && profile.worlds)
      ? profile.worlds
      : ["mercury"];
  const currentWorld = save && typeof save.world_id === "string" ? save.world_id : "";
  const display = String(account.display || (profile && profile.display) || saveResponse.name || handle);
  const badges = profile && Array.isArray(profile.badges) ? profile.badges : [];
  const ownedSet = new Set(["explorer"]);
  if (save && Array.isArray(save.owned_cosmetics)) {
    save.owned_cosmetics.forEach((id) => { if (typeof id === "string") ownedSet.add(id); });
  }
  const coins = save ? Number(save.coins) || 0 : Number(profile && profile.coins) || 0;
  const rebirths = save ? Number(save.prestige) || 0 : Number(profile && profile.rebirths) || 0;
  const clicks = save ? Number(save.clicks) || 0 : Number(profile && profile.stats && profile.stats.clicks) || 0;
  const playtime = save ? Number(save.playtime) || 0 : Number(profile && profile.stats && profile.stats.playtime) || 0;
  const totalEarned = save ? Number(save.total_earned) || 0 : Number(profile && profile.stats && profile.stats.total_earned) || 0;
  const gems = save ? Number(save.gems) || 0 : Number(profile && profile.gems) || 0;
  const golden = save ? Number(save.golden) || 0 : 0;
  const purchases = save ? Number(save.purchases) || 0 : 0;
  const quests = save && Array.isArray(save.quests) ? save.quests.length : 0;
  const daily = save ? Number(save.daily_streak) || 0 : 0;
  const rebirthLog = save && Array.isArray(save.rebirth_log) ? save.rebirth_log.slice().reverse() : [];
  const stats = profile && profile.stats ? profile.stats : {};
  const created = (profile && profile.created) || (save && save.created) || 0;
  const updated = (profile && profile.updated) || saveResponse.saved_at || 0;

  const statCards = [
    { label: t("stat.coins"), value: fmtNumber(coins), gold: true },
    { label: t("stat.rebirths"), value: fmtNumber(rebirths) },
    { label: t("stat.clicks"), value: fmtNumber(clicks) },
    { label: t("stat.playtime"), value: fmtPlaytime(playtime) },
    { label: t("stat.achievements"), value: `${achievements.length} / ${ACHIEVEMENTS.length}` },
    { label: t("stat.worlds"), value: `${worlds.length} / ${WORLDS.length}` },
    { label: t("stat.gems"), value: fmtNumber(gems) },
    { label: t("stat.golden"), value: fmtNumber(golden) },
  ];

  container.innerHTML = `
    <div class="subpage-inner">
      <div class="dash-header">
        <div>
          <p class="eyebrow">${escapeHtml(t("dashboard.eyebrow"))}</p>
          <h1>${escapeHtml(t("dashboard.title", { name: display }))}</h1>
          <p>${escapeHtml(t("dashboard.subtitle"))}</p>
        </div>
        <div class="dash-actions">
          <button class="btn btn-ghost btn-sm" type="button" data-dash-refresh>${icon("rebirth")}<span>${escapeHtml(t("dashboard.refresh"))}</span></button>
          <button class="btn btn-ghost btn-sm" type="button" data-dash-logout>${icon("arrow-right")}<span>${escapeHtml(t("dashboard.logout"))}</span></button>
        </div>
      </div>

      ${save ? "" : `<div class="lb-search-result" style="margin-bottom:18px"><span>${escapeHtml(t("dashboard.noSave"))}</span><a href="#download">${escapeHtml(t("download.button"))}</a></div>`}

      <div class="dash-grid">
        ${statCards.map((card) => `<div class="dash-stat${card.gold ? " is-gold" : ""}"><span>${escapeHtml(card.label)}</span><strong>${escapeHtml(card.value)}</strong></div>`).join("")}
      </div>

      <div class="dash-columns">
        <div class="dash-stack">
          <section class="panel-card reveal">
            <h2>${escapeHtml(t("dashboard.profile"))}</h2>
            <div class="profile-look">
              <div class="profile-look-avatar"><img src="${avatarSrc(look)}" alt="" width="64" height="64"></div>
              <div>
                <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:4px">
                  <strong style="font-family:var(--font-display);font-size:1.15rem">${escapeHtml(display)}</strong>
                  ${badges.length ? badgeHtml(badges) : ""}
                </div>
                <span class="profile-handle" style="display:block;margin:0 0 4px">@${escapeHtml(handle)}</span>
                <div class="profile-meta" style="font-size:.72rem">
                  <span>${escapeHtml(t("dashboard.memberSince", { date: formatDate(created) }))}</span>
                  ${updated > 0 ? `<span>${escapeHtml(t("dashboard.lastSaved", { date: formatDate(updated, true) }))}</span>` : ""}
                </div>
              </div>
            </div>
            <div class="profile-stats" style="margin-bottom:14px">
              <div class="mini-stat"><span>${escapeHtml(t("stat.totalEarned"))}</span><strong>${escapeHtml(fmtNumber(totalEarned))}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.purchases"))}</span><strong>${escapeHtml(fmtNumber(purchases))}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.quests"))}</span><strong>${escapeHtml(fmtNumber(quests))}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.daily"))}</span><strong>${escapeHtml(fmtNumber(daily))}</strong></div>
            </div>
            <div class="progress-row">
              <div class="progress-head"><span>${escapeHtml(t("achievements.title"))}</span><strong>${escapeHtml(t("achievements.progress", { unlocked: achievements.length, total: ACHIEVEMENTS.length }))}</strong></div>
              <div class="progress"><span style="width:${Math.min(100, (achievements.length / ACHIEVEMENTS.length) * 100)}%"></span></div>
            </div>
            <div class="progress-row">
              <div class="progress-head"><span>${escapeHtml(t("stat.worlds"))}</span><strong>${escapeHtml(`${worlds.length} / ${WORLDS.length}`)}</strong></div>
              <div class="progress"><span style="width:${Math.min(100, (worlds.length / WORLDS.length) * 100)}%"></span></div>
            </div>
          </section>

          <section class="panel-card reveal">
            <h2>${escapeHtml(t("dashboard.appearance"))}</h2>
            <p class="muted cos-desc">${escapeHtml(t("dashboard.appearanceDesc"))}</p>
            <div data-cos-editor></div>
          </section>

          <section class="panel-card reveal">
            <h2>${escapeHtml(t("dashboard.planets"))}</h2>
            <div class="world-tags">
              ${WORLDS.map((world) => {
                const unlocked = worlds.includes(world.id);
                const current = currentWorld === world.id;
                return `<span class="world-tag${unlocked ? "" : " is-locked"}${current ? " is-current" : ""}" title="${escapeHtml(pick(world.desc))}">
                  <img src="./assets/img/planet_${world.id}.png" alt="" loading="lazy" width="18" height="18">
                  ${escapeHtml(pick(world.name))}
                </span>`;
              }).join("")}
            </div>
          </section>

          <section class="panel-card reveal">
            <h2>${escapeHtml(t("dashboard.achievements"))}</h2>
            <div class="ach-grid">${achievementHtml(unlockedSet)}</div>
          </section>
        </div>

        <div class="dash-stack">
          <section class="panel-card reveal">
            <h2>${escapeHtml(t("dashboard.ranking"))}</h2>
            <div class="rank-pills" style="margin-bottom:12px">
              <div class="rank-pill"><span>${escapeHtml(t("dashboard.rankCoins"))}</span><strong>${escapeHtml(rankLabel(coinRank))}</strong></div>
              <div class="rank-pill"><span>${escapeHtml(t("dashboard.rankRebirths"))}</span><strong>${escapeHtml(rankLabel(rebirthRank))}</strong></div>
            </div>
            <a class="btn btn-ghost btn-sm" href="#/player/${encodeURIComponent(handle)}">${icon("user")}<span>${escapeHtml(t("dashboard.viewPublicProfile"))}</span></a>
          </section>

          <section class="panel-card reveal">
            <h2>${escapeHtml(t("dashboard.history"))}</h2>
            ${rebirthLog.length ? `<div class="dash-history">${rebirthLog.slice(0, 20).map((entry) => {
              const points = Number(entry.points) || 0;
              const run = Number(entry.run) || 0;
              const time = Number(entry.playtime) || 0;
              const when = Number(entry.at) || 0;
              return `<div class="history-row">
                <div>
                  <strong>${escapeHtml(t("dashboard.rebirthEntry", { points }))}</strong>
                  <small>${escapeHtml(t("dashboard.rebirthMeta", { coins: fmtNumber(run), time: fmtPlaytime(time) }))}${when ? ` · ${escapeHtml(formatDate(when, true))}` : ""}</small>
                </div>
                <span class="history-points">+${points}</span>
              </div>`;
            }).join("")}</div>` : `<p class="muted" style="font-size:.84rem;margin:0">${escapeHtml(t("dashboard.noHistory"))}</p>`}
          </section>

          <section class="panel-card reveal">
            <h2>${escapeHtml(t("dashboard.settings"))}</h2>
            <div class="dash-account">
              <div class="dash-account-row"><span>${escapeHtml(t("dashboard.handle"))}</span><strong>@${escapeHtml(handle)}</strong></div>
              <div class="dash-account-row"><span>${escapeHtml(t("dashboard.displayName"))}</span><strong>${escapeHtml(display)}</strong></div>
              <div class="dash-account-row"><span>${escapeHtml(t("dashboard.saveRev"))}</span><strong>${escapeHtml(String(Number(saveResponse.rev) || 0))}</strong></div>
              <div class="dash-account-row"><span>${escapeHtml(t("stat.gems"))}</span><strong>${escapeHtml(fmtNumber(gems))}</strong></div>
            </div>
            <form class="dash-name-form" data-name-form novalidate>
              <label class="field">
                <span>${escapeHtml(t("dashboard.nameLabel"))}</span>
                <input type="text" name="display" maxlength="20" value="${escapeHtml(display)}" autocomplete="nickname" autocapitalize="none" spellcheck="false" required>
                <small>${escapeHtml(t("dashboard.nameHint"))}</small>
              </label>
              <p class="form-error" data-name-error role="alert" hidden></p>
              <div class="dash-actions">
                <button class="btn btn-ghost btn-sm" type="submit">${escapeHtml(t("dashboard.changeName"))}</button>
              </div>
            </form>
            <p class="muted" style="font-size:.76rem;line-height:1.55;margin:14px 0">${escapeHtml(t("dashboard.newRecoveryDesc"))}</p>
            <div class="dash-actions">
              <button class="btn btn-ghost btn-sm" type="button" data-dash-recovery>${icon("shield")}<span>${escapeHtml(t("dashboard.newRecovery"))}</span></button>
              <button class="btn btn-danger btn-sm" type="button" data-dash-logout>${escapeHtml(t("dashboard.logout"))}</button>
            </div>
          </section>
        </div>
      </div>
    </div>`;

  container.querySelectorAll("[data-dash-refresh]").forEach((button) => {
    button.addEventListener("click", () => renderDashboardPage(container));
  });
  container.querySelectorAll("[data-dash-logout]").forEach((button) => {
    button.addEventListener("click", () => {
      document.dispatchEvent(new CustomEvent("aurumfall:logout"));
    });
  });
  const recoveryButton = container.querySelector("[data-dash-recovery]");
  if (recoveryButton) {
    recoveryButton.addEventListener("click", async () => {
      recoveryButton.disabled = true;
      try {
        const result = await api.newRecovery();
        if (result && result.recovery) showNewRecoveryModal(result.recovery);
      } catch (error) {
        if (error && error.status === 401) {
          clearSession();
          document.dispatchEvent(new CustomEvent("aurumfall:session-changed"));
          showLoginRequired(container);
          toast(t("dashboard.sessionExpired"), true);
        } else {
          toast(errorMessage(error), true);
        }
      } finally {
        recoveryButton.disabled = false;
      }
    });
  }
  initNicknameForm(container, display);
  initAppearanceEditor(container, { save, look, catalog, ownedSet, badges });
}
