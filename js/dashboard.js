import { ACHIEVEMENTS, WORLDS } from "./data.js";
import { fmtNumber, fmtPlaytime, formatDate, pick, t } from "./i18n.js";
import {
  api, clearSession, errorMessage, getAccount, hasSession, normalizeHandle,
} from "./api.js";
import {
  avatarSrc, badgeHtml, copyText, escapeHtml, icon, modalHeader, openModal, safeLook, toast,
} from "./ui.js";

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
  const [profileResult, coinsResult, rebirthsResult] = await Promise.allSettled([
    handle ? api.profile(handle) : Promise.reject(new Error("no_handle")),
    handle ? api.leaderboard("coins", handle) : Promise.reject(new Error("no_handle")),
    handle ? api.leaderboard("rebirths", handle) : Promise.reject(new Error("no_handle")),
  ]);
  const profile = profileResult.status === "fulfilled" ? profileResult.value : null;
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
      : ["earth"];
  const currentWorld = save && typeof save.world_id === "string" ? save.world_id : "";
  const display = String(account.display || (profile && profile.display) || saveResponse.name || handle);
  const badges = profile && Array.isArray(profile.badges) ? profile.badges : [];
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
                  <span>${escapeHtml(t("dashboard.lastSaved", { date: formatDate(updated, true) }))}</span>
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
}
