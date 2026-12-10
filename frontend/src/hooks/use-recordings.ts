"use client";

import { useCallback, useEffect, useState } from "react";
import { listRecordings } from "@/services/recordings-service";
import type { RecordingSummary } from "@/types/recording";

export interface UseRecordingsResult {
  recordings: RecordingSummary[];
  total: number;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
}

export function useRecordings(): UseRecordingsResult {
  const [recordings, setRecordings] = useState<RecordingSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listRecordings();
      setRecordings(data.items);
      setTotal(data.total);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load recordings.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { recordings, total, loading, error, refresh };
}
