import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClientError } from "@/services/api-client";
import {
  deleteRecordingById,
  getRecordingById,
  listRecordings,
} from "@/services/recordings-service";

describe("recordings-service", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("retrieves recording list and parses structured backend errors", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ items: [], total: 0 }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    const list = await listRecordings();
    expect(list.total).toBe(0);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: { code: "RECORDING_NOT_FOUND", message: "Not found" },
        }),
        { status: 404, headers: { "Content-Type": "application/json" } }
      )
    );

    await expect(getRecordingById("missing")).rejects.toBeInstanceOf(ApiClientError);

    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await expect(deleteRecordingById("rec_1")).resolves.toBeUndefined();
  });
});
