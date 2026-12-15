import { BADGES } from "./data.js";
import { t } from "./i18n.js";

const AVATAR_IDS = new Set([
  "explorer", "comet", "fox", "owl", "bot", "slime", "panda", "queen", "alien",
  "knight", "wizard", "dragon", "bee", "phantom", "ninja", "yeti", "pirate",
  "vampire", "pharaoh", "unicorn", "hacker", "glitch", "architect", "creator",
]);

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function icon(name, extraClass = "") {
  return `<svg class="icon ${extraClass}" aria-hidden="true"><use href="#i-${name}"></use></svg>`;
}

export function safeLook(look) {
  const source = look && typeof look === "object" ? look : {};
  const clean = (value) => (typeof value === "string" && /^[a-z0-9_]{1,32}$/.test(value) ? value : "");
  return {
    avatar: AVATAR_IDS.has(source.avatar) ? source.avatar : "explorer",
    overlay: clean(source.overlay),
    held: clean(source.held),
    aura: clean(source.aura),
    pet: clean(source.pet),
    bg: clean(source.bg),
  };
}

export function avatarSrc(look) {
  return `./assets/avatars/avatar_${safeLook(look).avatar}.png`;
}

export function badgeHtml(badges) {
  const list = Array.isArray(badges) ? badges : [];
  return BADGES.filter((badge) => list.includes(badge))
    .map((badge) => `<span class="badge badge-${badge}">${escapeHtml(t(`badge.${badge}`))}</span>`)
    .join("");
}

export function copyText(text) {
  const value = String(text ?? "");
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(value).then(() => true).catch(() => fallbackCopy(value));
  }
  return Promise.resolve(fallbackCopy(value));
}

function fallbackCopy(value) {
  try {
    const area = document.createElement("textarea");
    area.value = value;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    return ok;
  } catch (error) {
    return false;
  }
}

export function shareOrCopy(title, text, url) {
  if (navigator.share) {
    return navigator.share({ title, text, url }).then(() => "shared").catch((error) => {
      if (error && error.name === "AbortError") return "cancelled";
      return copyText(text).then((ok) => (ok ? "copied" : "failed"));
    });
  }
  return copyText(text).then((ok) => (ok ? "copied" : "failed"));
}

export function toast(message, isError = false, duration = 3800) {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const node = document.createElement("div");
  node.className = `toast${isError ? " is-error" : ""}`;
  node.textContent = message;
  root.appendChild(node);
  setTimeout(() => {
    node.style.opacity = "0";
    node.style.transform = "translateY(8px)";
    node.style.transition = "opacity .25s, transform .25s";
    setTimeout(() => node.remove(), 280);
  }, duration);
}

let activeModal = null;
let previousFocus = null;

export function openModal(html, options = {}) {
  const root = document.getElementById("modal-root");
  if (!root) return null;
  closeModal();
  previousFocus = document.activeElement;
  const backdrop = document.createElement("div");
  backdrop.className = "modal-backdrop";
  backdrop.innerHTML = html;
  root.appendChild(backdrop);
  document.body.classList.add("modal-open");
  activeModal = backdrop;
  const dialog = backdrop.querySelector(".modal");
  if (dialog) {
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
  }
  backdrop.addEventListener("mousedown", (event) => {
    if (event.target === backdrop) closeModal();
  });
  backdrop.querySelectorAll("[data-modal-close]").forEach((node) => {
    node.addEventListener("click", () => closeModal());
  });
  backdrop._onKey = (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      closeModal();
      return;
    }
    if (event.key !== "Tab" || !dialog) return;
    const items = Array.from(dialog.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled])'))
      .filter((node) => node.offsetParent !== null);
    if (!items.length) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };
  document.addEventListener("keydown", backdrop._onKey);
  const focusable = dialog ? dialog.querySelector("[autofocus], input, button, select, textarea, a[href]") : null;
  if (focusable) setTimeout(() => focusable.focus(), 30);
  if (typeof options.onClose === "function") backdrop._onClose = options.onClose;
  return backdrop;
}

export function closeModal() {
  const root = document.getElementById("modal-root");
  if (!root || !activeModal) return;
  const modal = activeModal;
  activeModal = null;
  if (modal._onKey) document.removeEventListener("keydown", modal._onKey);
  modal.remove();
  document.body.classList.remove("modal-open");
  if (typeof modal._onClose === "function") modal._onClose();
  if (previousFocus && typeof previousFocus.focus === "function") {
    try { previousFocus.focus(); } catch (error) { /* focus mogl zniknac */ }
  }
  previousFocus = null;
}

export function isModalOpen() {
  return Boolean(activeModal);
}

export function modalHeader(title, subtitle = "") {
  return `<div class="modal-header">
    <div>
      <h3>${escapeHtml(title)}</h3>
      ${subtitle ? `<p>${escapeHtml(subtitle)}</p>` : ""}
    </div>
    <button class="modal-close" type="button" data-modal-close aria-label="${escapeHtml(t("common.close"))}">${icon("close")}</button>
  </div>`;
}

let revealObserver = null;

export function setupReveal() {
  if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    document.querySelectorAll(".reveal").forEach((node) => node.classList.add("is-visible"));
    return;
  }
  if (!revealObserver) {
    revealObserver = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          revealObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.06, rootMargin: "0px 0px -30px 0px" });
  }
  refreshReveal(document);
}

export function refreshReveal(container = document) {
  const nodes = container.querySelectorAll ? container.querySelectorAll(".reveal:not(.is-visible)") : [];
  if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches || !revealObserver) {
    nodes.forEach((node) => node.classList.add("is-visible"));
    return;
  }
  nodes.forEach((node) => {
    // elementy juz widoczne w kadrze pokazujemy od razu, reszta czeka na scroll
    const rect = node.getBoundingClientRect();
    if (rect.top < window.innerHeight * 0.96 && rect.bottom > 0) node.classList.add("is-visible");
    else revealObserver.observe(node);
  });
}

export function debounce(fn, wait = 300) {
  let timer = 0;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
}
