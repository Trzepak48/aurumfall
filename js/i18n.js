import pl from "./locales/pl.js";
import en from "./locales/en.js";

const LOCALES = { pl, en };
const LANG_KEY = "aurumfall_lang";

function readLang() {
  try {
    const saved = localStorage.getItem(LANG_KEY);
    if (saved === "pl" || saved === "en") return saved;
  } catch (error) {
    // prywatny tryb przegladarki moze blokowac localStorage
  }
  return (navigator.language || "pl").toLowerCase().startsWith("pl") ? "pl" : "en";
}

let currentLang = readLang();

export function getLang() {
  return currentLang;
}

export function setLang(lang) {
  if (!LOCALES[lang]) return;
  currentLang = lang;
  try {
    localStorage.setItem(LANG_KEY, lang);
  } catch (error) {
    // bez localStorage jezyk nadal dziala w tej sesji
  }
  document.documentElement.lang = lang;
}

export function t(key, vars = {}) {
  const table = LOCALES[currentLang] || LOCALES.en;
  let text = table[key];
  if (text === undefined) text = LOCALES.en[key];
  if (text === undefined) text = LOCALES.pl[key];
  if (text === undefined) return key;
  return String(text).replace(/\{(\w+)\}/g, (match, name) =>
    Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : match,
  );
}

export function pick(value) {
  if (typeof value === "string") return value;
  if (!value || typeof value !== "object") return "";
  return value[currentLang] ?? value.en ?? value.pl ?? "";
}

export function applyTranslations(root = document) {
  document.documentElement.lang = currentLang;
  root.querySelectorAll("[data-i18n]").forEach((node) => {
    const key = node.getAttribute("data-i18n");
    if (key) node.textContent = t(key);
  });
  root.querySelectorAll("[data-i18n-placeholder]").forEach((node) => {
    const key = node.getAttribute("data-i18n-placeholder");
    if (key) node.setAttribute("placeholder", t(key));
  });
  root.querySelectorAll("[data-i18n-aria-label]").forEach((node) => {
    const key = node.getAttribute("data-i18n-aria-label");
    if (key) node.setAttribute("aria-label", t(key));
  });
  root.querySelectorAll("[data-i18n-title]").forEach((node) => {
    const key = node.getAttribute("data-i18n-title");
    if (key) node.setAttribute("title", t(key));
  });
  root.querySelectorAll("[data-i18n-alt]").forEach((node) => {
    const key = node.getAttribute("data-i18n-alt");
    if (key) node.setAttribute("alt", t(key));
  });
}

export function localeCode() {
  return currentLang === "pl" ? "pl-PL" : "en-GB";
}

export function formatDate(epochSeconds, withTime = false) {
  const date = new Date(Number(epochSeconds) * 1000);
  if (Number.isNaN(date.getTime())) return "—";
  const options = withTime
    ? { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }
    : { day: "2-digit", month: "short", year: "numeric" };
  return new Intl.DateTimeFormat(localeCode(), options).format(date);
}

export function formatReleaseDate(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(localeCode(), {
    day: "2-digit", month: "long", year: "numeric",
  }).format(date);
}

const UNITS = {
  pl: [
    [1_000, "tys."], [1_000_000, "mln"], [1_000_000_000, "mld"],
    [1e12, "bln"], [1e15, "bld"], [1e18, "try."], [1e21, "tryd."], [1e24, "kwadr."],
  ],
  en: [
    [1_000, "K"], [1_000_000, "M"], [1_000_000_000, "B"],
    [1e12, "T"], [1e15, "Q"], [1e18, "Qi"], [1e21, "Sx"], [1e24, "Sp"],
  ],
};

export function fmtNumber(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "0";
  const sign = number < 0 ? "-" : "";
  const absolute = Math.abs(number);
  if (absolute < 999.5) {
    if (Math.abs(absolute - Math.round(absolute)) < 0.05) return sign + String(Math.round(absolute));
    const text = absolute.toFixed(1);
    return sign + (currentLang === "pl" ? text.replace(".", ",") : text);
  }
  const units = UNITS[currentLang] || UNITS.en;
  for (const [size, suffix] of units) {
    const scaled = absolute / size;
    if (scaled < 999.5) {
      const fraction = scaled >= 100 ? 0 : scaled >= 10 ? 1 : 2;
      let text = scaled.toFixed(fraction).replace(/\.0+$/, "");
      if (currentLang === "pl") text = text.replace(".", ",");
      return `${sign}${text} ${suffix}`;
    }
  }
  let [mantissa, exponent] = absolute.toExponential(2).split("e");
  mantissa = mantissa.replace(/\.?0+$/, "");
  if (currentLang === "pl") mantissa = mantissa.replace(".", ",");
  return `${sign}${mantissa}e${Number(exponent)}`;
}

export function fmtPlaytime(seconds) {
  const value = Math.max(0, Number(seconds) || 0);
  if (value < 60) return `${Math.floor(value)} s`;
  if (value < 3600) {
    const minutes = Math.floor(value / 60);
    return `${minutes} min`;
  }
  const hours = value / 3600;
  if (hours < 100) {
    const text = hours.toFixed(1).replace(".", currentLang === "pl" ? "," : ".");
    return `${text} h`;
  }
  return `${Math.floor(hours).toLocaleString(localeCode())} h`;
}

export function fmtDuration(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0));
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const parts = [];
  if (days) parts.push(`${days}d`);
  if (hours) parts.push(`${hours}h`);
  if (minutes && !days) parts.push(`${minutes}m`);
  if (!parts.length) parts.push(`${Math.max(0, total)}s`);
  return parts.join(" ");
}

export function fmtRelativeTime(epochMs) {
  const diff = Math.max(0, Math.floor((Date.now() - epochMs) / 1000));
  if (diff < 60) return currentLang === "pl" ? "teraz" : "just now";
  if (diff < 3600) {
    const m = Math.floor(diff / 60);
    return currentLang === "pl" ? `${m} min temu` : `${m} min ago`;
  }
  if (diff < 86400) {
    const h = Math.floor(diff / 3600);
    return currentLang === "pl" ? `${h} godz. temu` : `${h} h ago`;
  }
  const d = Math.floor(diff / 86400);
  return currentLang === "pl" ? `${d} dni temu` : `${d} days ago`;
}
