import { FRONTEND_CONFIG } from "@/lib/config";
import type { ApiErrorEnvelope } from "@/types/api";

export class ApiClientError extends Error {
  constructor(
    message: string,
    public readonly statusCode: number,
    public readonly code: string = "API_ERROR",
    public readonly details?: unknown
  ) {
    super(message);
    this.name = "ApiClientError";
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { timeoutMs?: number } = {}
): Promise<T> {
  const { timeoutMs = 8000, headers, ...init } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const url = `${FRONTEND_CONFIG.apiBaseUrl}${path}`;

  try {
    const response = await fetch(url, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init.body ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      signal: controller.signal,
      cache: "no-store",
    });

    if (!response.ok) {
      let message = `Request failed with status ${response.status}`;
      let code = `HTTP_${response.status}`;
      let details: unknown;

      try {
        const body = (await response.json()) as Partial<ApiErrorEnvelope>;
        if (body?.error?.message) {
          message = body.error.message;
          code = body.error.code || code;
          details = body.error.details;
        }
      } catch {
        // Non-JSON error response
      }

      throw new ApiClientError(message, response.status, code, details);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof ApiClientError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiClientError("Backend request timed out.", 0, "TIMEOUT");
    }
    throw new ApiClientError(
      err instanceof Error ? err.message : "Unable to reach Echo backend.",
      0,
      "NETWORK_ERROR"
    );
  } finally {
    clearTimeout(timer);
  }
}
