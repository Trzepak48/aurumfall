import {
  api, clearSession, errorMessage, getAccount, hasSession, normalizeHandle, setSession,
} from "./api.js";
import { t } from "./i18n.js";
import {
  avatarSrc, closeModal, copyText, escapeHtml, icon, modalHeader, openModal, toast,
} from "./ui.js";

const NAME_RE = /^[\p{L}\p{N}][\p{L}\p{N}._-]*$/u;

function validName(value) {
  const clean = normalizeHandle(value);
  return clean.length >= 3 && clean.length <= 20 && NAME_RE.test(clean);
}

function validPassword(value) {
  return typeof value === "string" && value.length >= 6 && value.length <= 72;
}

function normalizeCode(value) {
  return String(value || "").toUpperCase().replace(/[^0-9A-F]/g, "");
}

function rememberLook(look) {
  const account = getAccount();
  if (!account || !look || typeof look !== "object") return;
  account.look = look;
  try {
    sessionStorage.setItem("aurumfall_account", JSON.stringify(account));
  } catch (error) {
    // brak sessionStorage nie blokuje wyswietlania avatara
  }
}

function refreshAccountLook() {
  const account = getAccount();
  if (!hasSession() || !account || !account.handle) return;
  api.profile(account.handle).then((profile) => {
    if (profile && profile.look) {
      rememberLook(profile.look);
      updateAccountUI();
    }
  }).catch(() => {});
}

function updateAccountUI() {
  const button = document.getElementById("account-btn");
  const label = document.getElementById("account-label");
  const avatar = document.getElementById("account-avatar");
  const mobile = document.getElementById("mobile-account-btn");
  const logged = hasSession();
  const account = getAccount();
  if (button) button.classList.toggle("is-logged", logged);
  if (logged) {
    const display = account && (account.display || account.handle) ? account.display || account.handle : t("nav.account");
    if (label) label.textContent = display;
    if (avatar) {
      avatar.hidden = false;
      avatar.innerHTML = `<img src="${avatarSrc(account && account.look)}" alt="" width="24" height="24">`;
    }
    if (mobile) mobile.textContent = t("nav.account");
  } else {
    if (label) label.textContent = t("nav.login");
    if (avatar) {
      avatar.hidden = true;
      avatar.innerHTML = "";
    }
    if (mobile) mobile.textContent = t("nav.login");
  }
}

function buildAuthHtml() {
  return `
    <div class="modal auth-modal">
      ${modalHeader(t("auth.accountTitle"), t("auth.passwordSafety"))}
      <div class="auth-tabs segmented" role="tablist" aria-label="${escapeHtml(t("auth.accountTitle"))}">
        <button class="segment is-active" type="button" role="tab" aria-selected="true" data-auth-tab="login">${escapeHtml(t("auth.tab.login"))}</button>
        <button class="segment" type="button" role="tab" aria-selected="false" data-auth-tab="register">${escapeHtml(t("auth.tab.register"))}</button>
        <button class="segment" type="button" role="tab" aria-selected="false" data-auth-tab="recover">${escapeHtml(t("auth.tab.recover"))}</button>
      </div>

      <form class="auth-form form" data-auth-panel="login" novalidate>
        <label class="field">
          <span>${escapeHtml(t("auth.name"))}</span>
          <input type="text" name="name" maxlength="20" autocomplete="username" autocapitalize="none" spellcheck="false" required>
          <small>${escapeHtml(t("auth.nameHint"))}</small>
        </label>
        <label class="field">
          <span>${escapeHtml(t("auth.password"))}</span>
          <input type="password" name="password" maxlength="72" autocomplete="current-password" required>
          <small>${escapeHtml(t("auth.passwordHint"))}</small>
        </label>
        <p class="form-error" data-auth-error role="alert" hidden></p>
        <button class="btn btn-gold auth-submit" type="submit">${escapeHtml(t("auth.loginBtn"))}</button>
        <div class="auth-switch">
          <button type="button" data-auth-tab="register">${escapeHtml(t("auth.noAccount"))}</button>
          <button type="button" data-auth-tab="recover">${escapeHtml(t("auth.forgot"))}</button>
        </div>
      </form>

      <form class="auth-form form" data-auth-panel="register" novalidate hidden>
        <label class="field">
          <span>${escapeHtml(t("auth.name"))}</span>
          <input type="text" name="name" maxlength="20" autocomplete="username" autocapitalize="none" spellcheck="false" required>
          <small>${escapeHtml(t("auth.nameHint"))}</small>
        </label>
        <label class="field">
          <span>${escapeHtml(t("auth.password"))}</span>
          <input type="password" name="password" maxlength="72" autocomplete="new-password" required>
          <small>${escapeHtml(t("auth.passwordHint"))}</small>
        </label>
        <p class="form-error" data-auth-error role="alert" hidden></p>
        <button class="btn btn-gold auth-submit" type="submit">${escapeHtml(t("auth.registerBtn"))}</button>
        <div class="auth-switch">
          <button type="button" data-auth-tab="login">${escapeHtml(t("auth.haveAccount"))}</button>
        </div>
      </form>

      <form class="auth-form form" data-auth-panel="recover" novalidate hidden>
        <label class="field">
          <span>${escapeHtml(t("auth.name"))}</span>
          <input type="text" name="name" maxlength="20" autocomplete="username" autocapitalize="none" spellcheck="false" required>
        </label>
        <label class="field">
          <span>${escapeHtml(t("auth.code"))}</span>
          <input type="text" name="code" maxlength="14" autocomplete="one-time-code" spellcheck="false" placeholder="XXXX-XXXX-XXXX" required>
          <small>${escapeHtml(t("auth.codeHint"))}</small>
        </label>
        <label class="field">
          <span>${escapeHtml(t("auth.newPassword"))}</span>
          <input type="password" name="password" maxlength="72" autocomplete="new-password" required>
          <small>${escapeHtml(t("auth.passwordHint"))}</small>
        </label>
        <p class="form-error" data-auth-error role="alert" hidden></p>
        <button class="btn btn-gold auth-submit" type="submit">${escapeHtml(t("auth.recoverBtn"))}</button>
        <div class="auth-switch">
          <button type="button" data-auth-tab="login">${escapeHtml(t("auth.backToLogin"))}</button>
        </div>
      </form>
    </div>`;
}

function setFormError(form, message) {
  const node = form.querySelector("[data-auth-error]");
  if (!node) return;
  node.textContent = message || "";
  node.hidden = !message;
}

function setBusy(form, busy) {
  const button = form.querySelector(".auth-submit");
  if (!button) return;
  if (busy) {
    button.dataset.label = button.textContent;
    button.textContent = t("auth.loading");
    button.disabled = true;
    form.querySelectorAll("input").forEach((input) => { input.disabled = true; });
  } else {
    button.textContent = button.dataset.label || button.textContent;
    button.disabled = false;
    form.querySelectorAll("input").forEach((input) => { input.disabled = false; });
  }
}

export function showRecoveryModal(code, mode = "register") {
  const title = t(mode === "recover" ? "auth.recoveryNewTitle" : "auth.recoveryTitle");
  const desc = t(mode === "recover" ? "auth.recoveryNewDesc" : "auth.recoveryDesc");
  const modal = openModal(`
    <div class="modal auth-modal">
      ${modalHeader(title)}
      <div class="recovery-box">
        <div class="recovery-icon">${icon("shield")}</div>
        <p class="recovery-desc">${escapeHtml(desc)}</p>
        <div class="recovery-code" id="auth-recovery-code">${escapeHtml(code)}</div>
        <p class="recovery-warning">${escapeHtml(t("auth.recoveryWarning"))}</p>
        <div class="modal-actions">
          <button class="btn btn-ghost" type="button" data-copy-recovery>${icon("copy")}<span>${escapeHtml(t("auth.recoveryCopy"))}</span></button>
          <button class="btn btn-gold" type="button" data-modal-close>${escapeHtml(t("auth.recoverySaved"))}</button>
        </div>
      </div>
    </div>`);
  if (!modal) return;
  const copy = modal.querySelector("[data-copy-recovery]");
  if (copy) {
    copy.addEventListener("click", async () => {
      const ok = await copyText(code);
      toast(ok ? t("common.copied") : t("common.error"), !ok);
    });
  }
}

function afterAuth(result, mode) {
  setSession(result.token, result.name);
  updateAccountUI();
  refreshAccountLook();
  if (result.recovery) {
    showRecoveryModal(result.recovery, mode === "recover" ? "recover" : "register");
  } else {
    closeModal();
  }
  toast(t("auth.welcome", { name: result.name || normalizeHandle(result.name) }));
  document.dispatchEvent(new CustomEvent("aurumfall:session-changed", { detail: { loggedIn: true } }));
}

async function handleSubmit(form, panel) {
  setFormError(form, "");
  const nameValue = form.querySelector("[name=name]") ? form.querySelector("[name=name]").value.trim() : "";
  const passwordValue = form.querySelector("[name=password]") ? form.querySelector("[name=password]").value : "";
  if (!validName(nameValue)) {
    setFormError(form, t("auth.invalidName"));
    return;
  }
  if (!validPassword(passwordValue)) {
    setFormError(form, t("auth.invalidPassword"));
    return;
  }
  let code = "";
  if (panel === "recover") {
    code = normalizeCode(form.querySelector("[name=code]") ? form.querySelector("[name=code]").value : "");
    if (code.length !== 12) {
      setFormError(form, t("auth.invalidCode"));
      return;
    }
  }
  setBusy(form, true);
  try {
    if (panel === "login") {
      const result = await api.login(nameValue, passwordValue);
      afterAuth(result, "login");
    } else if (panel === "register") {
      const result = await api.register(nameValue, passwordValue);
      afterAuth(result, "register");
    } else {
      const result = await api.recover(nameValue, code, passwordValue);
      afterAuth(result, "recover");
    }
  } catch (error) {
    setFormError(form, errorMessage(error));
    setBusy(form, false);
  }
}

export function openAuthModal(initialTab = "login") {
  const modal = openModal(buildAuthHtml());
  if (!modal) return;
  const dialog = modal.querySelector(".modal");
  if (!dialog) return;
  const panels = Array.from(dialog.querySelectorAll("[data-auth-panel]"));
  function switchTab(tab) {
    const target = ["login", "register", "recover"].includes(tab) ? tab : "login";
    dialog.querySelectorAll("[data-auth-tab]").forEach((button) => {
      const buttonTab = button.dataset.authTab;
      const isTop = button.classList.contains("segment");
      if (isTop) {
        const active = buttonTab === target;
        button.classList.toggle("is-active", active);
        button.setAttribute("aria-selected", active ? "true" : "false");
      }
    });
    panels.forEach((panel) => {
      const active = panel.dataset.authPanel === target;
      panel.hidden = !active;
      const errorNode = panel.querySelector("[data-auth-error]");
      if (errorNode) {
        errorNode.textContent = "";
        errorNode.hidden = true;
      }
    });
    const activePanel = panels.find((panel) => panel.dataset.authPanel === target);
    const firstInput = activePanel ? activePanel.querySelector("input") : null;
    if (firstInput) setTimeout(() => { try { firstInput.focus(); } catch (error) { /* ignore */ } }, 30);
  }
  dialog.querySelectorAll("[data-auth-tab]").forEach((button) => {
    button.addEventListener("click", () => switchTab(button.dataset.authTab));
  });
  panels.forEach((panel) => {
    panel.addEventListener("submit", (event) => {
      event.preventDefault();
      handleSubmit(panel, panel.dataset.authPanel);
    });
  });
  switchTab(initialTab);
}

function openAccountModal() {
  if (!hasSession()) {
    openAuthModal("login");
    return;
  }
  const account = getAccount();
  if (!account) {
    clearSession();
    updateAccountUI();
    openAuthModal("login");
    return;
  }
  const display = String(account.display || account.handle || "");
  const handle = String(account.handle || normalizeHandle(display));
  const modal = openModal(`
    <div class="modal auth-modal">
      ${modalHeader(t("auth.accountTitle"))}
      <div class="account-modal-body">
        <div class="profile-look">
          <div class="profile-look-avatar"><img src="${avatarSrc(account.look)}" alt="" width="64" height="64"></div>
          <div>
            <strong style="font-family:var(--font-display);font-size:1.15rem">${escapeHtml(display)}</strong>
            <span class="profile-handle" style="display:block;margin-top:3px">@${escapeHtml(handle)}</span>
          </div>
        </div>
        <div class="modal-actions" style="margin-top:18px">
          <a class="btn btn-gold" href="#/dashboard" data-modal-close>${icon("user")}<span>${escapeHtml(t("auth.openDashboard"))}</span></a>
          <a class="btn btn-ghost" href="#/player/${encodeURIComponent(handle)}" data-modal-close>${escapeHtml(t("dashboard.viewPublicProfile"))}</a>
          <button class="btn btn-danger" type="button" data-account-logout>${escapeHtml(t("auth.logout"))}</button>
        </div>
      </div>
    </div>`);
  if (!modal) return;
  const logout = modal.querySelector("[data-account-logout]");
  if (logout) {
    logout.addEventListener("click", () => {
      document.dispatchEvent(new CustomEvent("aurumfall:logout"));
    });
  }
}

async function logout() {
  try {
    await api.logout();
  } catch (error) {
    // token mogl juz wygasnac - i tak czyscimy sesje lokalna
  }
  clearSession();
  updateAccountUI();
  closeModal();
  toast(t("auth.loggedOut"));
  document.dispatchEvent(new CustomEvent("aurumfall:session-changed", { detail: { loggedIn: false } }));
}

export function initAuth() {
  updateAccountUI();
  refreshAccountLook();
  const accountButton = document.getElementById("account-btn");
  if (accountButton) {
    accountButton.addEventListener("click", () => {
      openAccountModal();
    });
  }
  const mobileButton = document.getElementById("mobile-account-btn");
  if (mobileButton) {
    mobileButton.addEventListener("click", () => {
      document.dispatchEvent(new CustomEvent("aurumfall:close-menu"));
      openAccountModal();
    });
  }
  document.addEventListener("aurumfall:open-login", () => openAuthModal("login"));
  document.addEventListener("aurumfall:logout", () => { logout(); });
}

export { updateAccountUI };
