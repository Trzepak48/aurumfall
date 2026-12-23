import { GALLERY, TRAILER } from "./data.js";
import {
  applyTranslations, getLang, pick, setLang, t,
} from "./i18n.js";
import { api, errorMessage, getAccount, hasSession } from "./api.js";
import { initHeroScene } from "./hero3d.js";
import {
  initEvents, initLeaderboard, renderStaticSections, rerenderStaticAndBoard,
} from "./sections.js";
import { initStats, initUpdates, rerenderStats, rerenderUpdates } from "./stats-updates.js";
import { renderLegalPage, renderProfilePage } from "./pages.js";
import { renderAcademyPage } from "./academy.js";
import { renderDashboardPage } from "./dashboard.js";
import { initAuth, updateAccountUI } from "./auth.js";
import { createSound } from "./audio.js";
import {
  closeModal, escapeHtml, icon, isModalOpen, refreshReveal, setupReveal, toast,
} from "./ui.js";

const META = {
  pl: {
    title: "Aurumfall — kosmiczny clicker | Oficjalna strona",
    desc: "Oficjalna strona gry Aurumfall: kosmiczny clicker na Windows. Pobierz grę, sprawdź ranking, profile graczy, aktualności i statystyki.",
  },
  en: {
    title: "Aurumfall — cosmic clicker | Official website",
    desc: "Official Aurumfall website: a cosmic clicker for Windows. Download the game, check the leaderboard, player profiles, updates and statistics.",
  },
};

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function updateMeta() {
  const meta = META[getLang()] || META.pl;
  document.title = meta.title;
  const desc = document.querySelector('meta[name="description"]');
  if (desc) desc.setAttribute("content", meta.desc);
  const ogTitle = document.querySelector('meta[property="og:title"]');
  if (ogTitle) ogTitle.setAttribute("content", meta.title);
  const ogDesc = document.querySelector('meta[property="og:description"]');
  if (ogDesc) ogDesc.setAttribute("content", meta.desc);
}

/* ---------------- Language ---------------- */

function updateLangUi() {
  const lang = getLang();
  document.querySelectorAll("#lang-toggle [data-lang]").forEach((node) => {
    node.classList.toggle("is-active", node.dataset.lang === lang);
  });
}

function initLanguage(sound) {
  updateLangUi();
  const toggle = document.getElementById("lang-toggle");
  if (!toggle) return;
  toggle.addEventListener("click", () => {
    const next = getLang() === "pl" ? "en" : "pl";
    setLang(next);
    applyTranslations();
    updateMeta();
    updateLangUi();
    updateTrailerLanguage();
    renderStaticSections();
    rerenderStats();
    rerenderUpdates();
    rerenderStaticAndBoard();
    updateAccountUI();
    if (sound) sound.setUi();
    refreshReveal(document);
    renderRoute();
  });
}

/* ---------------- Navigation ---------------- */

let removeLightbox = null;

function closeMobileMenu() {
  const menu = document.getElementById("mobile-menu");
  const toggle = document.getElementById("menu-toggle");
  if (!menu || !toggle) return;
  menu.hidden = true;
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-label", t("nav.menu"));
}

function initNav() {
  const menu = document.getElementById("mobile-menu");
  const toggle = document.getElementById("menu-toggle");
  if (menu && toggle) {
    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      const open = menu.hidden;
      menu.hidden = !open;
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      toggle.setAttribute("aria-label", t(open ? "nav.close" : "nav.menu"));
    });
    menu.addEventListener("click", (event) => {
      if (event.target.closest("a")) closeMobileMenu();
    });
    document.addEventListener("click", (event) => {
      if (menu.hidden) return;
      const header = document.getElementById("site-header");
      if (header && !header.contains(event.target)) closeMobileMenu();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !menu.hidden) closeMobileMenu();
    });
  }
  document.addEventListener("aurumfall:close-menu", closeMobileMenu);
  document.addEventListener("aurumfall:open-login", closeMobileMenu);

  document.addEventListener("click", (event) => {
    const anchor = event.target.closest('a[href^="#"]');
    if (!anchor) return;
    const href = anchor.getAttribute("href");
    if (!href || href === "#" || href.startsWith("#/")) return;
    if (window.location.hash !== href) return;
    event.preventDefault();
    closeMobileMenu();
    const target = document.getElementById(href.slice(1));
    if (target) target.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" });
    else window.scrollTo({ top: 0, behavior: reducedMotion() ? "auto" : "smooth" });
  });

  const header = document.getElementById("site-header");
  const navLinks = Array.from(document.querySelectorAll(".desktop-nav a"));
  let ticking = false;
  const update = () => {
    ticking = false;
    const subpage = document.body.classList.contains("is-subpage");
    if (header) header.classList.toggle("is-scrolled", window.scrollY > 12 || subpage);
    if (subpage) {
      navLinks.forEach((link) => link.classList.remove("is-active"));
      return;
    }
    const probe = window.scrollY + (header ? header.offsetHeight : 70) + 90;
    let current = "home";
    ["gameplay", "leaderboard", "updates", "faq"].forEach((id) => {
      const section = document.getElementById(id);
      if (section && section.offsetTop <= probe) current = id;
    });
    navLinks.forEach((link) => {
      const active = link.getAttribute("href") === `#${current}`;
      link.classList.toggle("is-active", active);
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  };
  window.addEventListener("scroll", () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(update);
  }, { passive: true });
  window.addEventListener("resize", update, { passive: true });
  window.__aurumfallUpdateScroll = update;
  update();

  const backTop = document.getElementById("back-top");
  if (backTop) {
    backTop.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: reducedMotion() ? "auto" : "smooth" });
    });
  }
}

/* ---------------- Hero ---------------- */

function initHero() {
  const canvas = document.getElementById("hero-canvas");
  if (!canvas) return;
  try {
    const ok = initHeroScene(canvas);
    if (!ok) {
      canvas.classList.remove("hero-canvas-ready");
      document.body.classList.remove("webgl-ready");
      document.body.classList.add("no-webgl");
    }
  } catch (error) {
    canvas.classList.remove("hero-canvas-ready");
    document.body.classList.remove("webgl-ready");
    document.body.classList.add("no-webgl");
  }
}

/* ---------------- Router ---------------- */

function hideSubpages() {
  ["profile-page", "dashboard-page", "legal-page", "academy-page"].forEach((id) => {
    const node = document.getElementById(id);
    if (node) node.hidden = true;
  });
}

function showSubpage(id) {
  const landing = document.getElementById("landing-page");
  if (landing) landing.hidden = true;
  hideSubpages();
  const target = document.getElementById(id);
  if (target) target.hidden = false;
}

function scrollToAnchor(hash) {
  const id = String(hash || "").replace(/^#/, "");
  if (!id || id.startsWith("/")) return;
  const target = document.getElementById(id);
  if (target) target.scrollIntoView({ behavior: "auto", block: "start" });
}

async function renderRoute() {
  closeMobileMenu();
  if (removeLightbox) removeLightbox();
  const raw = window.location.hash || "";
  const landing = document.getElementById("landing-page");
  const profilePage = document.getElementById("profile-page");
  const dashboardPage = document.getElementById("dashboard-page");
  const legalPage = document.getElementById("legal-page");
  const academyPage = document.getElementById("academy-page");

  if (raw === "#/academy") {
    document.body.classList.add("is-subpage");
    showSubpage("academy-page");
    window.scrollTo(0, 0);
    if (window.__aurumfallUpdateScroll) window.__aurumfallUpdateScroll();
    if (academyPage) {
      renderAcademyPage(academyPage);
      refreshReveal(academyPage);
    }
    return;
  }
  if (raw.startsWith("#/player/")) {
    document.body.classList.add("is-subpage");
    showSubpage("profile-page");
    window.scrollTo(0, 0);
    if (window.__aurumfallUpdateScroll) window.__aurumfallUpdateScroll();
    const part = raw.slice("#/player/".length).split("?")[0];
    if (profilePage) {
      await renderProfilePage(part, profilePage);
      refreshReveal(profilePage);
    }
    return;
  }
  if (raw === "#/dashboard") {
    document.body.classList.add("is-subpage");
    showSubpage("dashboard-page");
    window.scrollTo(0, 0);
    if (window.__aurumfallUpdateScroll) window.__aurumfallUpdateScroll();
    if (dashboardPage) {
      await renderDashboardPage(dashboardPage);
      refreshReveal(dashboardPage);
    }
    return;
  }
  if (raw === "#/privacy" || raw === "#/terms") {
    document.body.classList.add("is-subpage");
    showSubpage("legal-page");
    window.scrollTo(0, 0);
    if (window.__aurumfallUpdateScroll) window.__aurumfallUpdateScroll();
    if (legalPage) {
      renderLegalPage(raw === "#/terms" ? "terms" : "privacy", legalPage);
      refreshReveal(legalPage);
    }
    return;
  }

  document.body.classList.remove("is-subpage");
  if (landing) landing.hidden = false;
  hideSubpages();
  if (raw && raw !== "#home" && !raw.startsWith("#/")) {
    requestAnimationFrame(() => scrollToAnchor(raw));
  }
  if (window.__aurumfallUpdateScroll) window.__aurumfallUpdateScroll();
  refreshReveal(document);
}

function onSessionChanged() {
  updateAccountUI();
  const hash = window.location.hash || "";
  if (hash.startsWith("#/dashboard") || hash.startsWith("#/player/")) renderRoute();
}

/* ---------------- Gallery lightbox ---------------- */

function initGallery() {
  const grid = document.getElementById("gallery-grid");
  if (!grid) return;
  grid.addEventListener("click", (event) => {
    const button = event.target.closest("[data-gallery-index]");
    if (!button) return;
    openLightbox(Number(button.dataset.galleryIndex) || 0);
  });
}

function openLightbox(startIndex) {
  if (removeLightbox) removeLightbox();
  if (!GALLERY.length) return;
  let index = ((startIndex % GALLERY.length) + GALLERY.length) % GALLERY.length;
  const previousFocus = document.activeElement;
  const node = document.createElement("div");
  node.className = "lightbox";
  node.setAttribute("role", "dialog");
  node.setAttribute("aria-modal", "true");
  node.setAttribute("aria-label", t("gameplay.gallery.title"));
  document.body.appendChild(node);
  document.body.classList.add("modal-open");

  const onKey = (event) => {
    if (event.key === "Escape") { destroy(); return; }
    if (event.key === "ArrowLeft") { event.preventDefault(); go(index - 1); }
    if (event.key === "ArrowRight") { event.preventDefault(); go(index + 1); }
  };
  function destroy() {
    document.removeEventListener("keydown", onKey);
    node.remove();
    if (!isModalOpen()) document.body.classList.remove("modal-open");
    if (previousFocus && typeof previousFocus.focus === "function") {
      try { previousFocus.focus(); } catch (error) { /* focus mogl zniknac */ }
    }
    removeLightbox = null;
  }
  function go(next) {
    index = ((next % GALLERY.length) + GALLERY.length) % GALLERY.length;
    render();
  }
  function render() {
    const item = GALLERY[index];
    if (!item) return;
    const caption = t(`gameplay.gallery.${item.key}`);
    node.innerHTML = `
      <div class="lightbox-inner">
        <button class="lightbox-close" type="button" data-lightbox-close aria-label="${escapeHtml(t("gameplay.gallery.close"))}">${icon("close")}</button>
        <button class="lightbox-nav lightbox-prev" type="button" data-lightbox-prev aria-label="${escapeHtml(t("gameplay.gallery.prev"))}">${icon("chevron-left")}</button>
        <img src="./${escapeHtml(pick(item.src))}" alt="${escapeHtml(pick(item.alt))}" width="1600" height="900">
        <button class="lightbox-nav lightbox-next" type="button" data-lightbox-next aria-label="${escapeHtml(t("gameplay.gallery.next"))}">${icon("chevron-right")}</button>
        <p class="lightbox-caption">${escapeHtml(caption)} <span>· ${index + 1} / ${GALLERY.length}</span></p>
      </div>`;
    node.querySelector("[data-lightbox-close]").addEventListener("click", destroy);
    node.querySelector("[data-lightbox-prev]").addEventListener("click", () => go(index - 1));
    node.querySelector("[data-lightbox-next]").addEventListener("click", () => go(index + 1));
  }
  node.addEventListener("click", (event) => {
    if (event.target === node) destroy();
  });
  document.addEventListener("keydown", onKey);
  render();
  const closeButton = node.querySelector("[data-lightbox-close]");
  if (closeButton) closeButton.focus();
  removeLightbox = destroy;
}

/* ---------------- Trailer ---------------- */

function updateTrailerLanguage() {
  const video = document.getElementById("trailer-video");
  const play = document.getElementById("trailer-play");
  if (!video) return;
  const media = TRAILER[getLang()] || TRAILER.pl;
  const source = video.querySelector("source");
  if (!source) return;
  const nextSrc = `./${media.src}`;
  const nextPoster = `./${media.poster}`;
  if (play) play.setAttribute("aria-label", t("gameplay.trailer.play"));
  if (source.getAttribute("src") === nextSrc && video.getAttribute("poster") === nextPoster) return;
  video.pause();
  source.setAttribute("src", nextSrc);
  video.setAttribute("poster", nextPoster);
  if (play) play.classList.remove("is-hidden");
  video.load();
}

function initTrailer(sound) {
  const video = document.getElementById("trailer-video");
  const play = document.getElementById("trailer-play");
  const fullscreen = document.getElementById("trailer-fullscreen");
  if (!video) return;
  if (play) {
    play.addEventListener("click", () => {
      video.play().then(() => play.classList.add("is-hidden")).catch(() => {
        play.classList.remove("is-hidden");
        toast(t("common.error"), true);
      });
    });
  }
  video.addEventListener("play", () => {
    if (play) play.classList.add("is-hidden");
    sound.pauseAmbient();
  });
  video.addEventListener("pause", () => {
    if (!video.ended) sound.resumeAmbient();
  });
  video.addEventListener("ended", () => {
    sound.resumeAmbient();
    if (play) play.classList.remove("is-hidden");
  });
  if (fullscreen) {
    fullscreen.addEventListener("click", () => {
      const target = video;
      if (typeof target.requestFullscreen === "function") {
        target.requestFullscreen().catch(() => {});
      } else if (typeof target.webkitEnterFullscreen === "function") {
        target.webkitEnterFullscreen();
      } else if (typeof target.webkitRequestFullscreen === "function") {
        target.webkitRequestFullscreen();
      }
    });
  }
}

/* ---------------- Download ---------------- */

function initDownload() {
  document.addEventListener("click", (event) => {
    if (event.button !== 0) return;
    const link = event.target.closest('a[href*="/releases/download/"][href*="Aurumfall-Setup.exe"]');
    if (!link) return;
    toast(t("download.started"), false, 9000);
  });
}

/* ---------------- Help forms ---------------- */

function installId() {
  const key = "aurumfall_site_install";
  let id = "";
  try { id = localStorage.getItem(key) || ""; } catch (error) { id = ""; }
  if (!/^[A-Za-z0-9-]{8,64}$/.test(id)) {
    let generated = "";
    try {
      generated = crypto.randomUUID();
    } catch (error) {
      generated = "";
    }
    if (!/^[A-Za-z0-9-]{8,64}$/.test(generated)) {
      generated = `site-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    }
    id = generated.replace(/[^A-Za-z0-9-]/g, "").slice(0, 64);
    try { localStorage.setItem(key, id); } catch (error) { /* ignore */ }
  }
  return id;
}

function setStatus(node, message, isError) {
  if (!node) return;
  node.textContent = message || "";
  node.classList.toggle("is-error", Boolean(isError));
}

function setFormBusy(form, busy) {
  const button = form.querySelector('button[type="submit"]');
  if (!button) return;
  if (busy) {
    button.dataset.label = button.textContent;
    button.textContent = t("help.form.sending");
    button.disabled = true;
  } else {
    button.textContent = button.dataset.label || button.textContent;
    button.disabled = false;
  }
}

function initForms() {
  const tabs = Array.from(document.querySelectorAll("[data-help-tab]"));
  const feedbackForm = document.getElementById("feedback-form");
  const bugForm = document.getElementById("bug-form");
  function switchHelp(tab) {
    tabs.forEach((button) => {
      const active = button.dataset.helpTab === tab;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
    });
    if (feedbackForm) feedbackForm.hidden = tab !== "feedback";
    if (bugForm) bugForm.hidden = tab !== "bug";
  }
  tabs.forEach((button) => {
    button.addEventListener("click", () => switchHelp(button.dataset.helpTab === "bug" ? "bug" : "feedback"));
  });

  if (feedbackForm) {
    const status = document.getElementById("feedback-status");
    feedbackForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const messageField = document.getElementById("feedback-message");
      const categoryField = document.getElementById("feedback-category");
      const message = messageField ? messageField.value.trim() : "";
      if (message.length < 10) {
        setStatus(status, t("help.form.tooShort"), true);
        if (messageField) messageField.focus();
        return;
      }
      if (message.length > 2000) {
        setStatus(status, t("help.form.tooLong"), true);
        if (messageField) messageField.focus();
        return;
      }
      setStatus(status, "", false);
      setFormBusy(feedbackForm, true);
      try {
        const versionNode = document.getElementById("download-version");
        const version = versionNode && versionNode.dataset.version ? versionNode.dataset.version : "website";
        const result = await api.feedback({
          install: installId(),
          message,
          category: categoryField ? categoryField.value : "feedback",
          version: `web-${version}`.slice(0, 24),
          platform: String(navigator.userAgent || "web").slice(0, 80),
          diag: JSON.stringify({ lang: getLang(), page: window.location.hash || "#home", w: window.innerWidth, h: window.innerHeight }).slice(0, 800),
        });
        const ticket = result && result.id ? ` ${t("help.form.ticket", { id: result.id })}` : "";
        setStatus(status, `${t("help.form.successFeedback")}${ticket}`, false);
        feedbackForm.reset();
        toast(t("help.form.successFeedback"));
      } catch (error) {
        setStatus(status, errorMessage(error), true);
      } finally {
        setFormBusy(feedbackForm, false);
      }
    });
  }

  if (bugForm) {
    const status = document.getElementById("bug-status");
    bugForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const messageField = document.getElementById("bug-message");
      const actionsField = document.getElementById("bug-actions");
      const categoryField = document.getElementById("bug-category");
      const nameField = document.getElementById("bug-name");
      const message = messageField ? messageField.value.trim() : "";
      const actions = actionsField ? actionsField.value.trim() : "";
      if (message.length < 10) {
        setStatus(status, t("help.form.tooShort"), true);
        if (messageField) messageField.focus();
        return;
      }
      if (message.length > 4000) {
        setStatus(status, t("help.form.tooLong"), true);
        if (messageField) messageField.focus();
        return;
      }
      if (actions.length > 2000) {
        setStatus(status, t("help.form.tooLong"), true);
        if (actionsField) actionsField.focus();
        return;
      }
      setStatus(status, "", false);
      setFormBusy(bugForm, true);
      try {
        let handle = "";
        if (hasSession()) {
          const account = getAccount();
          handle = account ? String(account.display || account.handle || "") : "";
        }
        if (!handle && nameField) handle = nameField.value.trim();
        await api.report({
          message,
          actions,
          category: categoryField ? categoryField.value : "bug",
          handle: handle.slice(0, 24),
          version: "website",
          platform: String(navigator.userAgent || "web").slice(0, 80),
        });
        setStatus(status, t("help.form.successBug"), false);
        bugForm.reset();
        toast(t("help.form.successBug"));
      } catch (error) {
        setStatus(status, errorMessage(error), true);
      } finally {
        setFormBusy(bugForm, false);
      }
    });
  }
}

/* ---------------- Boot ---------------- */

let routeRendering = false;
async function safeRenderRoute() {
  if (routeRendering) return;
  routeRendering = true;
  try {
    await renderRoute();
  } finally {
    routeRendering = false;
  }
}

function boot() {
  applyTranslations();
  updateMeta();
  updateTrailerLanguage();
  renderStaticSections();
  setupReveal();

  initHero();
  const sound = createSound();
  sound.init();

  initLanguage(sound);
  initAuth();
  initNav();
  initGallery();
  initTrailer(sound);
  initDownload();
  initForms();
  initLeaderboard();
  initStats();
  initUpdates();
  initEvents();

  document.addEventListener("aurumfall:session-changed", onSessionChanged);
  window.addEventListener("hashchange", () => { safeRenderRoute(); });
  safeRenderRoute();

  const main = document.getElementById("main-content");
  if (main && "MutationObserver" in window) {
    let scheduled = false;
    const observer = new MutationObserver(() => {
      if (scheduled) return;
      scheduled = true;
      requestAnimationFrame(() => {
        scheduled = false;
        refreshReveal(main);
      });
    });
    observer.observe(main, { childList: true, subtree: true });
  }

  const status = document.getElementById("lb-status");
  if (status && !status.dataset.bound) status.dataset.bound = "1";
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", boot);
} else {
  boot();
}
