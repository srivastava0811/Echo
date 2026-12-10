"use client";

import { useCallback, useEffect, useState } from "react";
import { deleteRecordingById, getRecordingById } from "@/services/recordings-service";
import type { RecordingSession } from "@/types/recording";

export interface UseRecordingDetailResult {
  recording: RecordingSession | null;
  loading: boolean;
  error: string | null;
  deleting: boolean;
  refresh: () => Promise<void>;
  remove: () => Promise<boolean>;
}

export function useRecordingDetail(recordingId: string): UseRecordingDetailResult {
  const [recording, setRecording] = useState<RecordingSession | null>(null);
  const [loading, setLoading] = useState(true);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getRecordingById(recordingId);
      setRecording(data);
      setError(null);
    } catch (err) {
      setRecording(null);
      setError(err instanceof Error ? err.message : "Failed to load recording.");
    } finally {
      setLoading(false);
    }
  }, [recordingId]);

  const remove = useCallback(async (): Promise<boolean> => {
    setDeleting(true);
    try {
      await deleteRecordingById(recordingId);
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete recording.");
      return false;
    } finally {
      setDeleting(false);
    }
  }, [recordingId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { recording, loading, error, deleting, refresh, remove };
}
