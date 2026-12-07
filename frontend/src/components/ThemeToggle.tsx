import { useEffect, useState } from "react";
import { Monitor, Moon, Sun } from "lucide-react";

type ThemePref = "system" | "light" | "dark";

const STORAGE_KEY = "briefready-theme";

function readStoredTheme(): ThemePref {
  try {
    const val = localStorage.getItem(STORAGE_KEY);
    if (val === "light" || val === "dark") return val;
  } catch {
    // ignore storage blocked
  }
  return "system";
}

function applyThemeMeta(pref: ThemePref) {
  const meta = document.querySelector('meta[name="color-scheme"]');
  const content = pref === "system" ? "light dark" : pref;
  if (meta) {
    meta.setAttribute("content", content);
  }
  if (pref === "system") {
    document.documentElement.removeAttribute("data-theme");
  } else {
    document.documentElement.setAttribute("data-theme", pref);
  }
}

export function ThemeToggle() {
  const [pref, setPref] = useState<ThemePref>(() => readStoredTheme());

  useEffect(() => {
    applyThemeMeta(pref);
  }, [pref]);

  useEffect(() => {
    function onStorage(e: StorageEvent) {
      if (e.key === STORAGE_KEY) {
        const next: ThemePref =
          e.newValue === "light" || e.newValue === "dark" ? e.newValue : "system";
        setPref(next);
      }
    }
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  function selectTheme(next: ThemePref) {
    setPref(next);
    try {
      if (next === "system") {
        localStorage.removeItem(STORAGE_KEY);
      } else {
        localStorage.setItem(STORAGE_KEY, next);
      }
    } catch {
      // ignore storage errors
    }
  }

  return (
    <div className="theme-group" role="group" aria-label="Color theme">
      <button
        type="button"
        className={`theme-btn ${pref === "system" ? "is-selected" : ""}`}
        aria-pressed={pref === "system"}
        onClick={() => selectTheme("system")}
        title="Follow system color scheme"
      >
        <Monitor size={14} aria-hidden="true" />
        <span className="theme-label">Auto</span>
      </button>
      <button
        type="button"
        className={`theme-btn ${pref === "light" ? "is-selected" : ""}`}
        aria-pressed={pref === "light"}
        onClick={() => selectTheme("light")}
        title="Light theme"
      >
        <Sun size={14} aria-hidden="true" />
        <span className="theme-label">Light</span>
      </button>
      <button
        type="button"
        className={`theme-btn ${pref === "dark" ? "is-selected" : ""}`}
        aria-pressed={pref === "dark"}
        onClick={() => selectTheme("dark")}
        title="Dark theme"
      >
        <Moon size={14} aria-hidden="true" />
        <span className="theme-label">Dark</span>
      </button>
    </div>
  );
}
