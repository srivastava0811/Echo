export const DEFAULT_ALLOWED_DEMO_ORIGINS = [
  "http://localhost:8080",
  "http://127.0.0.1:8080",
  "https://huggingface.co",
  "https://news.ycombinator.com",
  "https://finance.yahoo.com",
] as const;

export const DEFAULT_BACKEND_API_BASE_URL = "http://127.0.0.1:8000/api/v1";
export const DEFAULT_FRONTEND_URL = "http://localhost:3100";

export function normalizeOrigin(rawUrl: string): string | null {
  try {
    const parsed = new URL(rawUrl);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return null;
    }
    return parsed.origin.toLowerCase();
  } catch {
    return null;
  }
}

export function isAuthorizedOrigin(
  rawUrl: string | undefined | null,
  allowedOrigins: readonly string[] = DEFAULT_ALLOWED_DEMO_ORIGINS,
  options?: { incognito?: boolean }
): boolean {
  if (options?.incognito) {
    return false;
  }
  if (!rawUrl) {
    return false;
  }
  try {
    const path = new URL(rawUrl).pathname;
    if (path === "/control.html" || path.startsWith("/api/lab/")) return false;
  } catch { return false; }
  const normalized = normalizeOrigin(rawUrl);
  if (!normalized) {
    return false;
  }
  const allowSet = new Set(
    allowedOrigins
      .map((origin) => normalizeOrigin(origin))
      .filter((origin): origin is string => origin !== null)
  );
  return allowSet.has(normalized);
}
