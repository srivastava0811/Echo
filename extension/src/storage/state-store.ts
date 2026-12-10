import type { RecordingSessionState } from "../types/recording";

const STORAGE_KEY = "echo_recording_session_state_v1";

export function createInitialState(): RecordingSessionState {
  return {
    status: "idle",
    recordingId: null,
    recordingName: "Product Catalog Recording",
    authorizedTabId: null,
    authorizedOrigin: null,
    startUrl: null,
    startedAt: null,
    completedAt: null,
    accumulatedDurationMs: 0,
    lastResumedAtMs: null,
    events: [],
    submittedRecordingId: null,
    errorMessage: null,
  };
}

export interface StateStorageAdapter {
  get(): Promise<RecordingSessionState>;
  set(state: RecordingSessionState): Promise<void>;
}

export class ChromeStateStorage implements StateStorageAdapter {
  async get(): Promise<RecordingSessionState> {
    const result = await chrome.storage.local.get(STORAGE_KEY);
    const saved = result[STORAGE_KEY] as RecordingSessionState | undefined;
    if (!saved) {
      return createInitialState();
    }
    return {
      ...createInitialState(),
      ...saved,
      events: Array.isArray(saved.events) ? saved.events : [],
    };
  }

  async set(state: RecordingSessionState): Promise<void> {
    await chrome.storage.local.set({ [STORAGE_KEY]: state });
  }
}

export function computeLiveDurationMs(
  state: RecordingSessionState,
  nowMs: number = Date.now()
): number {
  if (state.status === "recording" && state.lastResumedAtMs !== null) {
    return Math.max(0, state.accumulatedDurationMs + (nowMs - state.lastResumedAtMs));
  }
  return Math.max(0, state.accumulatedDurationMs);
}
