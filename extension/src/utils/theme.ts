export type ExtensionThemePreference = "system" | "dark" | "light";
export type ResolvedExtensionTheme = "dark" | "light";

export const THEME_STORAGE_KEY = "echo_theme_preference";

export function resolveExtensionTheme(
  preference: ExtensionThemePreference
): ResolvedExtensionTheme {
  if (preference === "dark" || preference === "light") {
    return preference;
  }
  if (typeof window !== "undefined" && typeof window.matchMedia === "function") {
    return window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  }
  return "dark";
}

export async function getStoredThemePreference(): Promise<ExtensionThemePreference> {
  try {
    if (typeof chrome !== "undefined" && chrome.storage?.local) {
      const result = await chrome.storage.local.get(THEME_STORAGE_KEY);
      const val = result[THEME_STORAGE_KEY];
      if (val === "dark" || val === "light" || val === "system") {
        return val;
      }
    }
  } catch {
    // Ignore storage unavailability in non-extension test environments
  }
  return "dark";
}

export async function setStoredThemePreference(
  preference: ExtensionThemePreference
): Promise<ResolvedExtensionTheme> {
  try {
    if (typeof chrome !== "undefined" && chrome.storage?.local) {
      await chrome.storage.local.set({ [THEME_STORAGE_KEY]: preference });
    }
  } catch {
    // Ignore storage unavailability
  }
  const resolved = resolveExtensionTheme(preference);
  applyDocumentTheme(resolved);
  return resolved;
}

export function applyDocumentTheme(resolved: ResolvedExtensionTheme): void {
  if (typeof document !== "undefined") {
    document.documentElement.dataset.theme = resolved;
  }
}

export function nextThemePreference(
  current: ExtensionThemePreference
): ExtensionThemePreference {
  if (current === "dark") return "light";
  if (current === "light") return "system";
  return "dark";
}
