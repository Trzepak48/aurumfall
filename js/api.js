import { API_BASE } from "./data.js";
import { t } from "./i18n.js";

const TOKEN_KEY = "aurumfall_token";
const ACCOUNT_KEY = "aurumfall_account";
const REQUEST_TIMEOUT = 15000;

export class ApiError extends Error {
  constructor(code, status = 0) {
    super(code || "generic");
    this.name = "ApiError";
    this.code = code || "generic";
    this.status = status;
  }
}

export function normalizeHandle(text) {
  return String(text || "").normalize("NFKC").trim().toLowerCase().slice(0, 20);
}

function readStorage(key) {
  try {
    return sessionStorage.getItem(key);
  } catch (error) {
    return null;
  }
}

function writeStorage(key, value) {
  try {
    sessionStorage.setItem(key, value);
  } catch (error) {
    // prywatny tryb moze blokowac sessionStorage; sesja zostaje w pamieci
  }
}

function removeStorage(key) {
  try {
    sessionStorage.removeItem(key);
  } catch (error) {
    // nic nie szkodzi
  }
}

let memoryToken = "";
let memoryAccount = null;

export function getToken() {
  return readStorage(TOKEN_KEY) || memoryToken || "";
}

export function getAccount() {
  const raw = readStorage(ACCOUNT_KEY);
  if (raw) {
    try {
      return JSON.parse(raw);
    } catch (error) {
      return null;
    }
  }
  return memoryAccount;
}

export function setSession(token, display) {
  const account = { display: String(display || "").slice(0, 24), handle: normalizeHandle(display) };
  memoryToken = token || "";
  memoryAccount = account;
  writeStorage(TOKEN_KEY, memoryToken);
  writeStorage(ACCOUNT_KEY, JSON.stringify(account));
  return account;
}

export function updateAccountDisplay(display) {
  const account = getAccount() || { handle: normalizeHandle(display) };
  account.display = String(display || account.display || "").slice(0, 24);
  if (!account.handle) account.handle = normalizeHandle(account.display);
  memoryAccount = account;
  writeStorage(ACCOUNT_KEY, JSON.stringify(account));
  return account;
}

export function updateAccountLook(look) {
  const account = getAccount();
  if (!account || !look || typeof look !== "object") return;
  account.look = look;
  memoryAccount = account;
  writeStorage(ACCOUNT_KEY, JSON.stringify(account));
}

export function clearSession() {
  memoryToken = "";
  memoryAccount = null;
  removeStorage(TOKEN_KEY);
  removeStorage(ACCOUNT_KEY);
}

export function hasSession() {
  return Boolean(getToken());
}

export function errorMessage(error) {
  if (error instanceof ApiError) {
    const key = `err.${error.code}`;
    const translated = t(key);
    if (translated !== key) return translated;
  }
  return t("err.generic");
}

async function request(path, options = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT);
  const headers = { Accept: "application/json" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  const token = options.auth === false ? "" : getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      method: options.method || "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: controller.signal,
      cache: "no-store",
      credentials: "omit",
    });
    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      data = null;
    }
    if (!response.ok) {
      const code = data && typeof data.error === "string" ? data.error : "generic";
      throw new ApiError(code, response.status);
    }
    return data;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error && error.name === "AbortError") throw new ApiError("timeout", 0);
    throw new ApiError("network", 0);
  } finally {
    clearTimeout(timeout);
  }
}

export function cosmeticImageUrl(kind, id) {
  const safe = typeof id === "string" && /^[a-z0-9_]{1,32}$/.test(id) ? id : "";
  if (!safe) return "";
  if (kind === "bg") return `${API_BASE}/cosmetics/avatar_bg_${safe}_0.png`;
  if (!["avatar", "overlay", "held", "aura", "pet"].includes(kind)) return "";
  return `${API_BASE}/cosmetics/${kind}_${safe}.png`;
}

export const api = {
  health: () => request("/api/health", { auth: false }),
  register: (name, password) =>
    request("/api/register", { method: "POST", body: { name, password }, auth: false }),
  login: (name, password) =>
    request("/api/login", { method: "POST", body: { name, password }, auth: false }),
  logout: () => request("/api/logout", { method: "POST" }),
  recover: (name, code, password) =>
    request("/api/recover", { method: "POST", body: { name, code, password }, auth: false }),
  newRecovery: () => request("/api/recovery", { method: "POST" }),
  getSave: () => request("/api/save"),
  leaderboard: (sort = "coins", name = "") => {
    const params = new URLSearchParams({ sort });
    if (name) params.set("name", name);
    return request(`/api/leaderboard?${params.toString()}`, { auth: false });
  },
  profile: (name) =>
    request(`/api/profile?${new URLSearchParams({ name }).toString()}`, { auth: false }),
  cosmetics: () => request("/api/cosmetics", { auth: false }),
  setLook: (look) => request("/api/profile/look", { method: "POST", body: { look } }),
  setName: (name) => request("/api/profile/name", { method: "POST", body: { name } }),
  stats: () => request("/api/stats", { auth: false }),
  events: () => request("/api/events", { auth: false }),
  feedback: (payload) =>
    request("/api/feedback", { method: "POST", body: payload }),
  report: (payload) =>
    request("/api/report", { method: "POST", body: payload, auth: false }),
};
