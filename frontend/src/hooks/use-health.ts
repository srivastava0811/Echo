"use client";

import { useCallback, useEffect, useState } from "react";
import { getBackendHealth } from "@/services/health-service";
import type { BackendHealth } from "@/types/api";

export interface UseHealthResult {
  health: BackendHealth | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
}

export function useHealth(pollIntervalMs: number = 30000): UseHealthResult {
  const [health, setHealth] = useState<BackendHealth | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const data = await getBackendHealth();
      setHealth(data);
      setError(null);
    } catch (err) {
      setHealth(null);
      setError(err instanceof Error ? err.message : "Backend unavailable");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    if (pollIntervalMs <= 0) return;
    const handle = window.setInterval(() => {
      void refresh();
    }, pollIntervalMs);
    return () => window.clearInterval(handle);
  }, [refresh, pollIntervalMs]);

  return { health, loading, error, refresh };
}
