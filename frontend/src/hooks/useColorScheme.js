import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "color-scheme";

function getStoredPreference() {
  try {
    const val = localStorage.getItem(STORAGE_KEY);
    if (val === "light" || val === "dark") return val;
  } catch {
    // ignore storage restriction
  }
  return "system";
}

function getSystemDark() {
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
}

export function useColorScheme() {
  const [preference, setPreference] = useState(getStoredPreference);
  const [systemIsDark, setSystemIsDark] = useState(getSystemDark);

  const resolvedTheme =
    preference === "system" ? (systemIsDark ? "dark" : "light") : preference;

  const applyMeta = useCallback((pref) => {
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) {
      meta.content = pref === "system" ? "light dark" : pref;
    }
  }, []);

  const updatePreference = useCallback(
    (nextPref) => {
      setPreference(nextPref);
      applyMeta(nextPref);
      try {
        if (nextPref === "system") {
          localStorage.removeItem(STORAGE_KEY);
        } else {
          localStorage.setItem(STORAGE_KEY, nextPref);
        }
      } catch {
        // ignore storage restriction
      }
    },
    [applyMeta]
  );

  useEffect(() => {
    applyMeta(preference);
  }, [preference, applyMeta]);

  useEffect(() => {
    const mql = window.matchMedia?.("(prefers-color-scheme: dark)");
    if (!mql) return;
    const onMediaChange = (e) => setSystemIsDark(e.matches);
    mql.addEventListener("change", onMediaChange);

    const onStorage = (e) => {
      if (e.key === STORAGE_KEY) {
        setPreference(getStoredPreference());
      }
    };
    window.addEventListener("storage", onStorage);
    return () => {
      mql.removeEventListener("change", onMediaChange);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  return { preference, resolvedTheme, setThemePreference: updatePreference };
}
