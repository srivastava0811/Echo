import { appendAndConsolidateEvent } from "../services/event-normalizer";
import { sanitizeUrl } from "../services/sanitizer";
import { submitRecordingToBackend } from "../services/backend-client";
import {
  computeLiveDurationMs,
  createInitialState,
  type StateStorageAdapter,
} from "../storage/state-store";
import type {
  BrowserEvent,
  RecordingCreateRequest,
  RecordingSessionState,
} from "../types/recording";
import {
  DEFAULT_ALLOWED_DEMO_ORIGINS,
  isAuthorizedOrigin,
  normalizeOrigin,
} from "../utils/url-authorization";

export class RecordingStateManager {
  constructor(
    private readonly storage: StateStorageAdapter,
    private readonly allowedOrigins: readonly string[] = DEFAULT_ALLOWED_DEMO_ORIGINS
  ) {}

  async getState(): Promise<RecordingSessionState> {
    return this.storage.get();
  }

  async startRecording(params: {
    tabId: number;
    url: string;
    incognito?: boolean;
    name?: string;
    nowMs?: number;
  }): Promise<RecordingSessionState> {
    const current = await this.storage.get();
    if (current.status === "recording" || current.status === "paused") {
      throw new Error("A recording session is already active. Stop or cancel it first.");
    }
    if (!isAuthorizedOrigin(params.url, this.allowedOrigins, { incognito: params.incognito })) {
      throw new Error(
        "Recording is restricted to authorized local demonstration websites in standard browser tabs."
      );
    }

    const origin = normalizeOrigin(params.url);
    if (!origin) {
      throw new Error("Invalid demonstration website URL.");
    }

    const nowMs = params.nowMs ?? Date.now();
    const recordingId = `rec_${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
    const cleanUrl = sanitizeUrl(params.url);

    const initialNavEvent: BrowserEvent = {
      id: `evt_${crypto.randomUUID().replace(/-/g, "").slice(0, 10)}`,
      recording_id: recordingId,
      sequence_number: 1,
      timestamp: new Date(nowMs).toISOString(),
      type: "navigate",
      page_url: cleanUrl,
      parameters: { url: cleanUrl },
      semantic_context: "Started demonstration recording",
      selectors: [],
    };

    const nextState: RecordingSessionState = {
      status: "recording",
      recordingId,
      recordingName: params.name?.trim() || "Product Catalog Recording",
      authorizedTabId: params.tabId,
      authorizedOrigin: origin,
      startUrl: cleanUrl,
      startedAt: new Date(nowMs).toISOString(),
      completedAt: null,
      accumulatedDurationMs: 0,
      lastResumedAtMs: nowMs,
      events: [initialNavEvent],
      submittedRecordingId: null,
      errorMessage: null,
    };
    await this.storage.set(nextState);
    return nextState;
  }

  async pauseRecording(nowMs: number = Date.now()): Promise<RecordingSessionState> {
    const current = await this.storage.get();
    if (current.status !== "recording") {
      throw new Error("Cannot pause unless recording is active.");
    }
    const updatedDuration = computeLiveDurationMs(current, nowMs);
    const nextState: RecordingSessionState = {
      ...current,
      status: "paused",
      accumulatedDurationMs: updatedDuration,
      lastResumedAtMs: null,
      errorMessage: null,
    };
    await this.storage.set(nextState);
    return nextState;
  }

  async resumeRecording(nowMs: number = Date.now()): Promise<RecordingSessionState> {
    const current = await this.storage.get();
    if (current.status !== "paused") {
      throw new Error("Cannot resume unless recording is paused.");
    }
    const nextState: RecordingSessionState = {
      ...current,
      status: "recording",
      lastResumedAtMs: nowMs,
      errorMessage: null,
    };
    await this.storage.set(nextState);
    return nextState;
  }

  async stopRecording(nowMs: number = Date.now()): Promise<RecordingSessionState> {
    const current = await this.storage.get();
    if (current.status !== "recording" && current.status !== "paused") {
      throw new Error("No active or paused recording to stop.");
    }
    const finalDuration = computeLiveDurationMs(current, nowMs);
    const nextState: RecordingSessionState = {
      ...current,
      status: "completed",
      completedAt: new Date(nowMs).toISOString(),
      accumulatedDurationMs: finalDuration,
      lastResumedAtMs: null,
      errorMessage: null,
    };
    await this.storage.set(nextState);
    return nextState;
  }

  async cancelRecording(): Promise<RecordingSessionState> {
    const reset = createInitialState();
    await this.storage.set(reset);
    return reset;
  }

  async clearRecording(): Promise<RecordingSessionState> {
    const reset = createInitialState();
    await this.storage.set(reset);
    return reset;
  }

  async renameRecording(name: string): Promise<RecordingSessionState> {
    const current = await this.storage.get();
    const nextState: RecordingSessionState = {
      ...current,
      recordingName: name.trim() || current.recordingName,
    };
    await this.storage.set(nextState);
    return nextState;
  }

  async recordEvent(
    tabId: number | undefined,
    rawEvent: Omit<BrowserEvent, "recording_id" | "sequence_number">
  ): Promise<RecordingSessionState> {
    const current = await this.storage.get();
    if (current.status !== "recording" || !current.recordingId) {
      return current;
    }
    if (tabId !== undefined && current.authorizedTabId !== null && tabId !== current.authorizedTabId) {
      return current;
    }
    if (!isAuthorizedOrigin(rawEvent.page_url, this.allowedOrigins)) {
      return current;
    }

    const candidate: BrowserEvent = {
      ...rawEvent,
      recording_id: current.recordingId,
      sequence_number: current.events.length + 1,
      page_url: sanitizeUrl(rawEvent.page_url),
    };

    const nextEvents = appendAndConsolidateEvent(current.events, candidate);
    const nextState: RecordingSessionState = {
      ...current,
      events: nextEvents,
    };
    await this.storage.set(nextState);
    return nextState;
  }

  async handleTabNavigation(
    tabId: number,
    url: string | undefined,
    title?: string
  ): Promise<RecordingSessionState | null> {
    const current = await this.storage.get();
    if (
      (current.status !== "recording" && current.status !== "paused") ||
      current.authorizedTabId !== tabId
    ) {
      return null;
    }

    if (!url) return current;

    if (!isAuthorizedOrigin(url, this.allowedOrigins)) {
      const stopped = await this.pauseRecording();
      const errored: RecordingSessionState = {
        ...stopped,
        errorMessage:
          "Recording paused automatically because the tab navigated outside authorized demonstration origins.",
      };
      await this.storage.set(errored);
      return errored;
    }

    if (current.status !== "recording" || !current.recordingId) {
      return current;
    }

    const cleanUrl = sanitizeUrl(url);
    const lastNav = [...current.events].reverse().find((e) => e.type === "navigate");
    if (lastNav && lastNav.page_url === cleanUrl) {
      return current;
    }

    return this.recordEvent(tabId, {
      id: `evt_${crypto.randomUUID().replace(/-/g, "").slice(0, 10)}`,
      timestamp: new Date().toISOString(),
      type: "navigate",
      page_url: cleanUrl,
      page_title: title || null,
      parameters: { url: cleanUrl },
      selectors: [],
      semantic_context: "Navigated within authorized demonstration site",
    });
  }

  async submitRecording(params: {
    name: string;
    description?: string;
    userConfirmed: boolean;
    submitFn?: (payload: RecordingCreateRequest) => Promise<{ id: string }>;
  }): Promise<RecordingSessionState> {
    const current = await this.storage.get();
    if (!params.userConfirmed) {
      throw new Error("You must review and confirm submission before transmitting data.");
    }
    if (current.status !== "completed") {
      throw new Error("Stop recording and review events before submitting.");
    }
    if (
      !current.recordingId ||
      !current.authorizedOrigin ||
      !current.startUrl ||
      !current.startedAt ||
      current.events.length === 0
    ) {
      throw new Error("No valid recorded events available to submit.");
    }

    const processingState: RecordingSessionState = {
      ...current,
      status: "processing",
      recordingName: params.name.trim() || current.recordingName,
      errorMessage: null,
    };
    await this.storage.set(processingState);

    const payload: RecordingCreateRequest = {
      schema_version: "1.0.0",
      id: current.recordingId,
      name: processingState.recordingName,
      description: params.description?.trim() || undefined,
      authorized_origin: current.authorizedOrigin,
      start_url: current.startUrl,
      started_at: current.startedAt,
      completed_at: current.completedAt || new Date().toISOString(),
      duration_ms: current.accumulatedDurationMs,
      user_confirmed_submission: true,
      events: current.events,
    };

    try {
      const sender = params.submitFn ?? submitRecordingToBackend;
      const saved = await sender(payload);
      const completedState: RecordingSessionState = {
        ...processingState,
        status: "completed",
        submittedRecordingId: saved.id,
        errorMessage: null,
      };
      await this.storage.set(completedState);
      return completedState;
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to submit recording.";
      const errorState: RecordingSessionState = {
        ...processingState,
        status: "error",
        errorMessage: message,
      };
      await this.storage.set(errorState);
      return errorState;
    }
  }
}
