"use client";

import { useCallback, useEffect, useRef } from "react";

/** Serialize refreshes, pause hidden/editing views, and fence late responses. */
export function useRefreshLoop(
  load: (isCurrent: () => boolean, background: boolean) => Promise<void>,
  paused = false,
  intervalMs = 5000
) {
  const refreshRef = useRef<() => Promise<void>>(async () => {});
  const previousLoad = useRef(load);
  const loaded = useRef(false);

  useEffect(() => {
    if (previousLoad.current !== load) {
      previousLoad.current = load;
      loaded.current = false;
    }
    let active = true;
    let inFlight = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const schedule = () => {
      timer = setTimeout(() => {
        if (document.visibilityState === "hidden") schedule();
        else void refresh();
      }, intervalMs);
    };
    async function refresh() {
      if (!active || paused || inFlight) return;
      clearTimeout(timer);
      inFlight = true;
      try {
        await load(() => active, loaded.current);
      } finally {
        inFlight = false;
        if (active) {
          loaded.current = true;
          schedule();
        }
      }
    }
    const onVisible = () => {
      if (document.visibilityState !== "hidden") void refresh();
    };
    refreshRef.current = refresh;
    if (!paused) void refresh();
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("focus", onVisible);
    return () => {
      active = false;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("focus", onVisible);
    };
  }, [load, paused, intervalMs]);

  return useCallback(() => refreshRef.current(), []);
}
