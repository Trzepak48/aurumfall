import { t } from "./i18n.js";

const SOUND_KEY = "aurumfall_sound";
const VOLUME_KEY = "aurumfall_volume";

function readBool(key, fallback) {
  try {
    const value = localStorage.getItem(key);
    return value === null ? fallback : value === "1";
  } catch (error) {
    return fallback;
  }
}

function readVolume() {
  try {
    const value = Number(localStorage.getItem(VOLUME_KEY));
    return Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 60;
  } catch (error) {
    return 60;
  }
}

function write(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch (error) {
    // prywatny tryb moze blokowac localStorage
  }
}

export function createSound() {
  let enabled = readBool(SOUND_KEY, false);
  let volume = readVolume();
  let videoPlaying = false;
  let unlocked = false;
  let lastClick = 0;

  const ambient = new Audio("./assets/audio/ambient.mp3");
  ambient.loop = true;
  ambient.preload = "none";
  const click = new Audio("./assets/audio/ui-click.wav");
  click.preload = "none";

  function applyVolume() {
    ambient.volume = Math.max(0, Math.min(1, (volume / 100) * 0.38));
    click.volume = Math.max(0, Math.min(1, (volume / 100) * 0.18));
  }

  function setUi() {
    const toggle = document.getElementById("sound-toggle");
    const panel = document.getElementById("sound-panel");
    const panelButton = document.getElementById("sound-panel-btn");
    const label = document.getElementById("sound-label");
    const use = document.getElementById("sound-icon-use");
    const range = document.getElementById("sound-volume");
    const output = document.getElementById("sound-volume-value");
    if (toggle) {
      toggle.classList.toggle("is-on", enabled);
      toggle.setAttribute("aria-pressed", enabled ? "true" : "false");
      toggle.setAttribute("aria-label", t(enabled ? "sound.on" : "sound.off"));
    }
    if (label) label.textContent = t(enabled ? "sound.on" : "sound.off");
    if (use) use.setAttribute("href", enabled ? "#i-volume" : "#i-mute");
    if (range) range.value = String(volume);
    if (output) output.textContent = `${volume}%`;
    if (panel && panelButton) {
      panelButton.setAttribute("aria-expanded", panel.hidden ? "false" : "true");
    }
  }

  function playAmbient() {
    if (!enabled || videoPlaying || volume <= 0) return;
    applyVolume();
    ambient.play().catch(() => {
      // przegladarka moze poczekac na gest uzytkownika
    });
  }

  function pauseAmbient() {
    videoPlaying = true;
    ambient.pause();
  }

  function resumeAmbient() {
    videoPlaying = false;
    if (enabled) playAmbient();
  }

  function playClick() {
    if (!enabled || volume <= 0) return;
    const now = performance.now();
    if (now - lastClick < 55) return;
    lastClick = now;
    try {
      click.currentTime = 0;
    } catch (error) {
      // some browsers throw before metadata loads
    }
    click.play().catch(() => {});
  }

  function unlock() {
    unlocked = true;
    if (enabled) playAmbient();
  }

  function init() {
    applyVolume();
    setUi();
    const toggle = document.getElementById("sound-toggle");
    const panel = document.getElementById("sound-panel");
    const panelButton = document.getElementById("sound-panel-btn");
    const range = document.getElementById("sound-volume");
    if (toggle) {
      toggle.addEventListener("click", () => {
        enabled = !enabled;
        write(SOUND_KEY, enabled ? "1" : "0");
        if (enabled) {
          playAmbient();
          if (panel) panel.hidden = false;
        } else {
          ambient.pause();
          if (panel) panel.hidden = true;
        }
        setUi();
      });
    }
    if (panelButton && panel) {
      panelButton.addEventListener("click", () => {
        panel.hidden = !panel.hidden;
        setUi();
      });
    }
    if (range) {
      range.addEventListener("input", () => {
        volume = Math.max(0, Math.min(100, Number(range.value) || 0));
        write(VOLUME_KEY, String(volume));
        applyVolume();
        setUi();
        if (enabled) playAmbient();
      });
    }
    document.addEventListener("pointerdown", unlock, { once: true, capture: true });
    document.addEventListener("keydown", unlock, { once: true, capture: true });
    document.addEventListener("click", (event) => {
      if (!enabled) return;
      if (event.target.closest("#sound-toggle, #sound-panel-btn, #sound-panel, #sound-volume")) return;
      if (event.target.closest("button, .btn, .segment, summary, .gallery-item, .social-card, a[href]")) {
        playClick();
      }
    }, true);
    document.addEventListener("click", (event) => {
      if (!panel || panel.hidden) return;
      const widget = document.getElementById("sound-widget");
      if (widget && !widget.contains(event.target)) {
        panel.hidden = true;
        setUi();
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && panel && !panel.hidden) {
        panel.hidden = true;
        setUi();
      }
    });
  }

  return {
    init,
    setUi,
    playClick,
    pauseAmbient,
    resumeAmbient,
    get enabled() { return enabled; },
    get unlocked() { return unlocked; },
  };
}
