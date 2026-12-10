"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

export type ThemePreference = "dark" | "light" | "system";
export type ResolvedTheme = "dark" | "light";

const STORAGE_KEY = "echo-theme";

interface ThemeContextValue {
  theme: ThemePreference;
  resolvedTheme: ResolvedTheme;
  setTheme: (next: ThemePreference) => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "dark",
  resolvedTheme: "dark",
  setTheme: () => {},
});

function resolveSystemTheme(): ResolvedTheme {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return "dark";
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

function applyThemeToDocument(resolved: ResolvedTheme): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.dataset.theme = resolved;
  root.classList.remove("dark", "light");
  root.classList.add(resolved);
}

export function ThemeProvider({
  children,
  defaultTheme = "dark",
}: {
  children: React.ReactNode;
  defaultTheme?: ThemePreference;
}) {
  const [theme, setThemeState] = useState<ThemePreference>(defaultTheme);
  const [resolvedTheme, setResolvedTheme] = useState<ResolvedTheme>(
    defaultTheme === "light" ? "light" : "dark"
  );

  // Hydrate persisted preference from localStorage strictly inside client useEffect.
  useEffect(() => {
    let initial: ThemePreference = defaultTheme;
    try {
      const stored = window.localStorage.getItem(STORAGE_KEY);
      if (stored === "dark" || stored === "light" || stored === "system") {
        initial = stored;
      }
    } catch {
      // Ignore storage access restrictions
    }
    const nextResolved = initial === "system" ? resolveSystemTheme() : initial;
    setThemeState(initial);
    setResolvedTheme(nextResolved);
    applyThemeToDocument(nextResolved);
  }, [defaultTheme]);

  // Follow OS color scheme changes when set to "system".
  useEffect(() => {
    if (theme !== "system" || typeof window.matchMedia !== "function") {
      return;
    }
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const updateFromMedia = () => {
      const nextResolved: ResolvedTheme = media.matches ? "dark" : "light";
      setResolvedTheme(nextResolved);
      applyThemeToDocument(nextResolved);
    };
    updateFromMedia();
    media.addEventListener("change", updateFromMedia);
    return () => media.removeEventListener("change", updateFromMedia);
  }, [theme]);

  const setTheme = useCallback((next: ThemePreference) => {
    setThemeState(next);
    const nextResolved = next === "system" ? resolveSystemTheme() : next;
    setResolvedTheme(nextResolved);
    applyThemeToDocument(nextResolved);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Ignore storage write restrictions
    }
  }, []);

  const value = useMemo(
    () => ({ theme, resolvedTheme, setTheme }),
    [theme, resolvedTheme, setTheme]
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  return useContext(ThemeContext);
}

/**
 * Synchronous pre-hydration script injected in RootLayout to prevent FOUC
 * when restoring light, dark, or system themes before React mounts.
 */
export const THEME_INIT_SCRIPT = `
(function() {
  try {
    var stored = window.localStorage.getItem("${STORAGE_KEY}");
    var pref = (stored === "light" || stored === "dark" || stored === "system") ? stored : "dark";
    var resolved = pref === "system"
      ? (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")
      : pref;
    var root = document.documentElement;
    root.dataset.theme = resolved;
    root.classList.remove("dark", "light");
    root.classList.add(resolved);
  } catch (e) {}
})();
`;
