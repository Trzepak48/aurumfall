import { ACHIEVEMENTS, BADGES, WORLDS } from "./data.js";
import { fmtNumber, fmtPlaytime, formatDate, pick, t } from "./i18n.js";
import { api, errorMessage, getAccount, hasSession, normalizeHandle } from "./api.js";
import {
  avatarSrc, badgeHtml, copyText, escapeHtml, icon, safeLook, shareOrCopy, toast,
} from "./ui.js";

export function renderLegalPage(kind, container) {
  const allowed = kind === "terms" ? "terms" : "privacy";
  const prefix = `legal.${allowed}`;
  const paragraphs = allowed === "terms" ? 6 : 8;
  let body = "";
  for (let i = 1; i <= paragraphs; i++) {
    body += `<p>${escapeHtml(t(`${prefix}.p${i}`))}</p>`;
  }
  container.innerHTML = `
    <div class="subpage-inner">
      <a class="page-back" href="#home">${icon("chevron-left")}<span>${escapeHtml(t("legal.back"))}</span></a>
      <article class="legal-card">
        <h1>${escapeHtml(t(`${prefix}.title`))}</h1>
        <p class="legal-updated">${escapeHtml(t("legal.updated"))}</p>
        ${body}
        <a class="btn btn-ghost" href="#home">${escapeHtml(t("legal.back"))}</a>
      </article>
    </div>`;
}

function profileLoading(container) {
  container.innerHTML = `<div class="subpage-inner"><div class="subpage-loading"><span class="spinner"></span><span>${escapeHtml(t("profile.loading"))}</span></div></div>`;
}

function profileMessage(container, title, text, withBack = true) {
  container.innerHTML = `
    <div class="subpage-inner">
      ${withBack ? `<a class="page-back" href="#leaderboard">${icon("chevron-left")}<span>${escapeHtml(t("profile.backLeaderboard"))}</span></a>` : ""}
      <div class="panel-card empty-state">
        <strong>${escapeHtml(title)}</strong>
        <span>${escapeHtml(text)}</span>
      </div>
    </div>`;
}

function profileUrl(handle) {
  return `${location.origin}${location.pathname}#/player/${encodeURIComponent(handle)}`;
}

function rankText(rank) {
  const value = Number(rank) || 0;
  if (!value) return t("profile.rankUnranked");
  return `#${value}`;
}

function compareRow(label, mine, theirs, formatter) {
  const diff = (Number(theirs) || 0) - (Number(mine) || 0);
  const sign = diff > 0 ? "+" : "";
  return `<div class="compare-row"><span>${escapeHtml(label)}</span><strong class="${diff < 0 ? "is-negative" : ""}">${escapeHtml(`${sign}${formatter(Math.abs(diff))}`)}</strong></div>`;
}

export async function renderProfilePage(rawHandle, container) {
  const handle = normalizeHandle(decodeURIComponent(String(rawHandle || "")));
  if (!handle) {
    profileMessage(container, t("profile.notFound"), t("profile.notFoundDesc"));
    return;
  }
  profileLoading(container);
  let profile;
  try {
    profile = await api.profile(handle);
  } catch (error) {
    if (error && error.code === "no_user") {
      profileMessage(container, t("profile.notFound"), t("profile.notFoundDesc"));
    } else {
      profileMessage(container, t("profile.errLoad"), errorMessage(error));
    }
    return;
  }
  const [coinsBoard, rebirthBoard] = await Promise.allSettled([
    api.leaderboard("coins", handle),
    api.leaderboard("rebirths", handle),
  ]);
  const coinRank = coinsBoard.status === "fulfilled" && coinsBoard.value.me ? coinsBoard.value.me.rank : 0;
  const rebirthRank = rebirthBoard.status === "fulfilled" && rebirthBoard.value.me ? rebirthBoard.value.me.rank : 0;
  const look = safeLook(profile.look);
  const stats = profile.stats && typeof profile.stats === "object" ? profile.stats : {};
  const unlockedIds = Array.isArray(profile.achievement_ids) ? profile.achievement_ids : [];
  const unlockedSet = new Set(unlockedIds);
  const achievedCount = Array.isArray(profile.achievement_ids)
    ? unlockedIds.length
    : Math.max(0, Number(stats.achievements) || 0);
  const unlockedWorlds = Array.isArray(profile.worlds) && profile.worlds.length ? profile.worlds : ["mercury"];
  const badges = Array.isArray(profile.badges) ? profile.badges : [];
  const display = String(profile.display || profile.name || handle).slice(0, 60);
  const account = getAccount();
  const isOwn = Boolean(hasSession() && account && account.handle === handle);

  let compareHtml = "";
  if (!isOwn) {
    if (!hasSession()) {
      compareHtml = `<section class="panel-card reveal"><h2>${escapeHtml(t("profile.compareTitle"))}</h2><p class="muted" style="font-size:.85rem">${escapeHtml(t("profile.loginToCompare"))}</p><button class="btn btn-ghost btn-sm" type="button" data-open-login>${escapeHtml(t("dashboard.loginBtn"))}</button></section>`;
    } else {
      try {
        const own = await api.getSave();
        const mine = own.save && typeof own.save === "object" ? own.save : {};
        compareHtml = `
          <section class="panel-card reveal">
            <h2>${escapeHtml(t("profile.compareTitle"))}</h2>
            <div class="compare-list">
              ${compareRow(t("stat.coins"), mine.coins, profile.coins, (v) => fmtNumber(v))}
              ${compareRow(t("stat.rebirths"), mine.prestige, profile.rebirths, (v) => fmtNumber(v))}
              ${compareRow(t("stat.clicks"), mine.clicks, stats.clicks, (v) => fmtNumber(v))}
              ${compareRow(t("stat.playtime"), mine.playtime, stats.playtime, (v) => fmtPlaytime(v))}
              ${compareRow(t("stat.achievements"), Array.isArray(mine.achievements) ? mine.achievements.length : 0, achievedCount, (v) => fmtNumber(v))}
            </div>
          </section>`;
      } catch (error) {
        if (error && error.status === 401) {
          compareHtml = "";
        }
      }
    }
  }

  const rankBadge = coinRank > 0
    ? (coinRank <= 3 ? `<span class="profile-avatar-badge">TOP ${coinRank}</span>` : coinRank <= 100 ? `<span class="profile-avatar-badge">#${coinRank}</span>` : "")
    : "";

  container.innerHTML = `
    <div class="subpage-inner">
      <a class="page-back" href="#leaderboard">${icon("chevron-left")}<span>${escapeHtml(t("profile.backLeaderboard"))}</span></a>
      <div class="profile-hero reveal is-visible">
        <div class="profile-avatar-wrap">
          <img src="${avatarSrc(look)}" alt="${escapeHtml(display)}" width="124" height="124">
          ${rankBadge}
        </div>
        <div class="profile-title-block">
          <p class="eyebrow">${escapeHtml(t("profile.eyebrow"))}</p>
          <h1>${escapeHtml(display)}</h1>
          <div class="profile-handle">@${escapeHtml(profile.name || handle)}</div>
          ${badges.length ? `<div class="profile-badges">${badgeHtml(badges)}</div>` : ""}
          <div class="profile-meta">
            <span>${escapeHtml(t("profile.joined", { date: formatDate(profile.created) }))}</span>
            <span>${escapeHtml(t("profile.updated", { date: formatDate(profile.updated, true) }))}</span>
            ${isOwn ? `<span>· ${escapeHtml(t("profile.you"))}</span>` : ""}
          </div>
        </div>
        <div class="profile-actions">
          <button class="btn btn-ghost" type="button" data-profile-action="copy">${icon("copy")}<span>${escapeHtml(t("profile.copyLink"))}</span></button>
          <button class="btn btn-ghost" type="button" data-profile-action="share">${icon("external")}<span>${escapeHtml(t("profile.share"))}</span></button>
          <button class="btn btn-ghost" type="button" data-profile-action="share-ach">${icon("trophy")}<span>${escapeHtml(t("profile.shareAchievements"))}</span></button>
        </div>
      </div>
      <div class="profile-grid">
        <div class="dash-stack">
          <section class="panel-card reveal">
            <h2>${escapeHtml(t("profile.statsTitle"))}</h2>
            <div class="rank-pills">
              <div class="rank-pill"><span>${escapeHtml(t("profile.rankCoins"))}</span><strong>${escapeHtml(rankText(coinRank))}</strong></div>
              <div class="rank-pill"><span>${escapeHtml(t("profile.rankRebirths"))}</span><strong>${escapeHtml(rankText(rebirthRank))}</strong></div>
            </div>
            <div class="profile-stats">
              <div class="mini-stat is-gold"><span>${escapeHtml(t("stat.coins"))}</span><strong>${escapeHtml(fmtNumber(profile.coins))}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.rebirths"))}</span><strong>${escapeHtml(fmtNumber(profile.rebirths))}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.clicks"))}</span><strong>${escapeHtml(fmtNumber(stats.clicks))}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.playtime"))}</span><strong>${escapeHtml(fmtPlaytime(stats.playtime))}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.totalEarned"))}</span><strong>${escapeHtml(fmtNumber(stats.total_earned))}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.gems"))}</span><strong>${escapeHtml(fmtNumber(profile.gems))}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.achievements"))}</span><strong>${escapeHtml(`${achievedCount} / ${ACHIEVEMENTS.length}`)}</strong></div>
              <div class="mini-stat"><span>${escapeHtml(t("stat.worlds"))}</span><strong>${escapeHtml(`${unlockedWorlds.length} / ${WORLDS.length}`)}</strong></div>
            </div>
          </section>
          <section class="panel-card reveal">
            <h2>${escapeHtml(t("profile.look"))}</h2>
            <div class="profile-look">
              <div class="profile-look-avatar"><img src="${avatarSrc(look)}" alt="" width="64" height="64"></div>
              <div>
                <div class="profile-look-tags">
                  <span class="look-tag">${escapeHtml(look.avatar)}</span>
                  ${look.overlay ? `<span class="look-tag">${escapeHtml(look.overlay)}</span>` : ""}
                  ${look.held ? `<span class="look-tag">${escapeHtml(look.held)}</span>` : ""}
                  ${look.aura ? `<span class="look-tag">${escapeHtml(look.aura)}</span>` : ""}
                  ${look.pet ? `<span class="look-tag">${escapeHtml(look.pet)}</span>` : ""}
                  ${look.bg ? `<span class="look-tag">${escapeHtml(look.bg)}</span>` : ""}
                </div>
                <p class="muted" style="margin:8px 0 0;font-size:.76rem;line-height:1.55">${escapeHtml(t("profile.lookDesc"))}</p>
              </div>
            </div>
          </section>
          ${compareHtml}
        </div>
        <div class="dash-stack">
          <section class="panel-card reveal">
            <h2>${escapeHtml(t("profile.achievementsTitle"))}</h2>
            <div class="progress-row">
              <div class="progress-head"><span>${escapeHtml(t("achievements.title"))}</span><strong>${escapeHtml(t("achievements.progress", { unlocked: achievedCount, total: ACHIEVEMENTS.length }))}</strong></div>
              <div class="progress"><span style="width:${Math.min(100, (achievedCount / ACHIEVEMENTS.length) * 100)}%"></span></div>
            </div>
            <div class="ach-grid">
              ${ACHIEVEMENTS.map((achievement) => {
                const unlocked = unlockedSet.has(achievement.id);
                return `<div class="ach-card rarity-${achievement.rarity}${unlocked ? " is-unlocked" : ""}">
                  <span class="ach-icon">${icon(unlocked ? "check" : "star")}</span>
                  <div>
                    <strong>${escapeHtml(pick(achievement.name))}</strong>
                    <small>${escapeHtml(pick(achievement.desc))}</small>
                    <span class="ach-rarity">${escapeHtml(t(`rarity.${achievement.rarity}`))}</span>
                  </div>
                </div>`;
              }).join("")}
            </div>
          </section>
          <section class="panel-card reveal">
            <h2>${escapeHtml(t("profile.worldsTitle"))}</h2>
            <div class="world-tags">
              ${WORLDS.map((world) => {
                const unlocked = unlockedWorlds.includes(world.id);
                return `<span class="world-tag${unlocked ? "" : " is-locked"}" title="${escapeHtml(pick(world.desc))}">
                  <img src="./assets/img/planet_${world.id}.png" alt="" loading="lazy" width="18" height="18">
                  ${escapeHtml(pick(world.name))}${unlocked ? "" : " ·"}
                </span>`;
              }).join("")}
            </div>
          </section>
        </div>
      </div>
    </div>`;

  const url = profileUrl(handle);
  container.querySelectorAll("[data-profile-action]").forEach((button) => {
    button.addEventListener("click", async () => {
      const action = button.dataset.profileAction;
      if (action === "copy") {
        const ok = await copyText(url);
        toast(ok ? t("profile.copySuccess") : t("common.error"), !ok);
      } else if (action === "share") {
        const text = t("profile.shareText", {
          name: display,
          coins: fmtNumber(profile.coins),
          rebirths: fmtNumber(profile.rebirths),
          url,
        });
        const result = await shareOrCopy(`${display} — Aurumfall`, text, url);
        if (result === "copied") toast(t("profile.shareCopied"));
        else if (result === "failed") toast(t("common.error"), true);
      } else if (action === "share-ach") {
        const names = ACHIEVEMENTS.filter((item) => unlockedSet.has(item.id)).map((item) => pick(item.name));
        const list = names.length ? names.join(", ") : t("profile.noAchievements");
        const text = t("profile.shareAchText", { name: display, list, url });
        const result = await shareOrCopy(`${display} — Aurumfall`, text, url);
        if (result === "copied") toast(t("profile.shareCopied"));
        else if (result === "failed") toast(t("common.error"), true);
      }
    });
  });
  const loginButton = container.querySelector("[data-open-login]");
  if (loginButton) {
    loginButton.addEventListener("click", () => {
      document.dispatchEvent(new CustomEvent("aurumfall:open-login"));
    });
  }
}
