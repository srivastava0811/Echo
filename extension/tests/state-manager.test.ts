import { describe, expect, it } from "vitest";
import { RecordingStateManager } from "../src/background/state-manager";
import { createInitialState, type StateStorageAdapter } from "../src/storage/state-store";
import type { RecordingSessionState } from "../src/types/recording";
import { isAuthorizedOrigin } from "../src/utils/url-authorization";

class MemoryStorage implements StateStorageAdapter {
  private state: RecordingSessionState = createInitialState();

  async get(): Promise<RecordingSessionState> {
    return structuredClone(this.state);
  }

  async set(next: RecordingSessionState): Promise<void> {
    this.state = structuredClone(next);
  }
}

describe("RecordingStateManager & URL authorization", () => {
  it("blocks unauthorized origins and incognito tabs", async () => {
    expect(isAuthorizedOrigin("http://localhost:8080/")).toBe(true);
    expect(isAuthorizedOrigin("http://127.0.0.1:8080/")).toBe(true);
    expect(isAuthorizedOrigin("https://example.com")).toBe(false);
    expect(isAuthorizedOrigin("https://huggingface.co/models?sort=created")).toBe(true);
    expect(isAuthorizedOrigin("https://news.ycombinator.com/newest")).toBe(true);
    expect(isAuthorizedOrigin("https://finance.yahoo.com/markets/stocks/most-active/")).toBe(true);
    expect(isAuthorizedOrigin("https://finance.yahoo.com.evil.test/")).toBe(false);
    expect(isAuthorizedOrigin("https://news.ycombinator.com.evil.test/newest")).toBe(false);
    expect(isAuthorizedOrigin("https://huggingface.co.evil.test/models")).toBe(false);
    expect(isAuthorizedOrigin("http://huggingface.co/models")).toBe(false);
    expect(isAuthorizedOrigin("https://huggingface.co/models", undefined, { incognito: true })).toBe(false);
    expect(isAuthorizedOrigin("http://localhost:3100/")).toBe(false);
    expect(isAuthorizedOrigin("http://localhost:8080/", undefined, { incognito: true })).toBe(false);

    const manager = new RecordingStateManager(new MemoryStorage());
    await expect(
      manager.startRecording({ tabId: 1, url: "https://example.com" })
    ).rejects.toThrow(/authorized/i);

    await expect(
      manager.startRecording({
        tabId: 1,
        url: "http://localhost:8080/",
        incognito: true,
      })
    ).rejects.toThrow(/authorized/i);
  });

  it("handles start, pause, resume, stop, and submit state transitions with accurate duration", async () => {
    const manager = new RecordingStateManager(new MemoryStorage());

    const started = await manager.startRecording({
      tabId: 42,
      url: "http://localhost:8080/",
      name: "Catalog Demo",
      nowMs: 1000,
    });
    expect(started.status).toBe("recording");
    expect(started.events).toHaveLength(1);

    const paused = await manager.pauseRecording(6000);
    expect(paused.status).toBe("paused");
    expect(paused.accumulatedDurationMs).toBe(5000);

    const resumed = await manager.resumeRecording(10000);
    expect(resumed.status).toBe("recording");

    const stopped = await manager.stopRecording(13500);
    expect(stopped.status).toBe("completed");
    expect(stopped.accumulatedDurationMs).toBe(8500);

    await expect(
      manager.submitRecording({
        name: "Catalog Demo",
        userConfirmed: false,
      })
    ).rejects.toThrow(/confirm/i);

    const submitted = await manager.submitRecording({
      name: "Catalog Demo",
      userConfirmed: true,
      submitFn: async (payload) => {
        expect(payload.user_confirmed_submission).toBe(true);
        expect(payload.duration_ms).toBe(8500);
        return { id: payload.id || "rec_saved" };
      },
    });
    expect(submitted.status).toBe("completed");
    expect(submitted.submittedRecordingId).toBe(started.recordingId);
  });
});
