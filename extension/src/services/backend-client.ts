import type {
  RecordingCreateRequest,
  RecordingSessionResponse,
} from "../types/recording";
import { DEFAULT_BACKEND_API_BASE_URL } from "../utils/url-authorization";

export class BackendApiError extends Error {
  constructor(
    message: string,
    public readonly statusCode?: number,
    public readonly code?: string
  ) {
    super(message);
    this.name = "BackendApiError";
  }
}

export async function checkBackendHealth(
  baseUrl: string = DEFAULT_BACKEND_API_BASE_URL
): Promise<{ ok: boolean; recordingCount?: number; message?: string }> {
  try {
    const response = await fetch(`${baseUrl}/health`, {
      method: "GET",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) {
      return { ok: false, message: `HTTP ${response.status}` };
    }
    const data = (await response.json()) as {
      status?: string;
      recording_count?: number;
    };
    return {
      ok: data.status === "ok",
      recordingCount: data.recording_count,
    };
  } catch {
    return { ok: false, message: "Backend unreachable" };
  }
}

export async function submitRecordingToBackend(
  payload: RecordingCreateRequest,
  baseUrl: string = DEFAULT_BACKEND_API_BASE_URL
): Promise<RecordingSessionResponse> {
  const response = await fetch(`${baseUrl}/recordings`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    let message = `Backend rejected submission (HTTP ${response.status})`;
    let code: string | undefined;
    try {
      const errBody = (await response.json()) as {
        error?: { code?: string; message?: string };
      };
      if (errBody?.error?.message) {
        message = errBody.error.message;
        code = errBody.error.code;
      }
    } catch {
      // Ignore JSON parse errors on non-JSON error responses
    }
    throw new BackendApiError(message, response.status, code);
  }

  return (await response.json()) as RecordingSessionResponse;
}
