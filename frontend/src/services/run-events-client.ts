import { FRONTEND_CONFIG } from "@/lib/config";
import { apiRequest } from "@/services/api-client";
import type { ExecutionEvent } from "@/types/events";

const TERMINAL_EVENT_TYPES = new Set([
  "generation.completed",
  "generation.failed",
  "generation.cancelled",
  "execution.completed",
  "execution.failed",
  "execution.cancelled",
]);

export const runEventsClient = {
  getHistory(runId: string, afterSequence = 0): Promise<ExecutionEvent[]> {
    return apiRequest<ExecutionEvent[]>(
      `/runs/${encodeURIComponent(runId)}/events/history?after_sequence=${afterSequence}`
    );
  },

  subscribe(
    runId: string,
    onEvent: (event: ExecutionEvent) => void,
    onDone?: () => void,
    onError?: (err: string) => void
  ): () => void {
    const url = `${FRONTEND_CONFIG.apiBaseUrl}/runs/${encodeURIComponent(runId)}/events`;
    let closed = false;

    if (typeof EventSource === "undefined") {
      // Fallback polling when running in minimal test environments without EventSource
      void this.getHistory(runId).then((events) => {
        if (!closed) {
          for (const evt of events) onEvent(evt);
          onDone?.();
        }
      });
      return () => {
        closed = true;
      };
    }

    const source = new EventSource(url);

    const handleMessage = (rawData: string) => {
      try {
        const parsed = JSON.parse(rawData) as ExecutionEvent;
        onEvent(parsed);
        if (TERMINAL_EVENT_TYPES.has(parsed.event_type)) {
          closed = true;
          source.close();
          onDone?.();
        }
      } catch {
        // Ignore non-JSON frames
      }
    };

    const eventNames = [
      "generation.started",
      "generation.completed",
      "generation.failed",
      "generation.cancelled",
      "agent.started",
      "agent.completed",
      "agent.failed",
      "agent.retrying",
      "validation.started",
      "validation.completed",
      "validation.failed",
      "approval.required",
      "approval.completed",
      "approval.rejected",
      "execution.queued",
      "execution.started",
      "execution.completed",
      "execution.failed",
      "execution.cancelled",
      "step.started",
      "step.completed",
      "step.failed",
      "output.generated",
      "snapshot.created",
      "summary.generated",
      "recovery.started",
      "recovery.classified",
      "recovery.tier_attempted",
      "recovery.candidates_found",
      "recovery.proposal_generated",
      "recovery.approval_requested",
      "recovery.approval_received",
      "recovery.rejected",
      "recovery.succeeded",
      "recovery.failed",
      "comparison.completed",
      "report.started",
      "report.completed",
      "report.failed",
      "monitor.dispatched",
      "monitor.validated",
      "condition.evaluated",
      "notification.generated",
    ];

    for (const evtName of eventNames) {
      source.addEventListener(evtName, (e: Event) => {
        const msg = e as MessageEvent<string>;
        if (msg.data) handleMessage(msg.data);
      });
    }

    source.onerror = () => {
      if (!closed) {
        source.close();
        onError?.("Event stream closed.");
        onDone?.();
      }
    };

    return () => {
      closed = true;
      source.close();
    };
  },
};
