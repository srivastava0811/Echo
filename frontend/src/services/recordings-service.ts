import { apiRequest } from "@/services/api-client";
import type { RecordingListResponse, RecordingSession } from "@/types/recording";

export async function listRecordings(): Promise<RecordingListResponse> {
  return apiRequest<RecordingListResponse>("/recordings", { method: "GET" });
}

export async function getRecordingById(recordingId: string): Promise<RecordingSession> {
  return apiRequest<RecordingSession>(
    `/recordings/${encodeURIComponent(recordingId)}`,
    { method: "GET" }
  );
}

export async function deleteRecordingById(recordingId: string): Promise<void> {
  await apiRequest<void>(`/recordings/${encodeURIComponent(recordingId)}`, {
    method: "DELETE",
  });
}
