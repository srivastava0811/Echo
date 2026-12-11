"use client";

import { ArrowRight, Globe } from "lucide-react";
import { EventTypeIcon, getEventTypeMeta } from "@/components/shared/event-type-icon";
import type { BrowserEvent } from "@/types/recording";
import { cn } from "@/lib/utils";

function summarizeEvent(event: BrowserEvent): string {
  const target =
    event.element?.accessible_name ||
    event.element?.associated_label ||
    event.element?.placeholder ||
    event.element?.element_id ||
    event.element?.tag_name ||
    "page";

  switch (event.type) {
    case "navigate":
      return event.parameters.url || event.page_url;
    case "input":
      return `Enter "${event.parameters.value ?? ""}" into ${target}`;
    case "select":
      return `Select "${event.parameters.selected_label || event.parameters.selected_value || ""}" in ${target}`;
    case "checkbox":
      return `${event.parameters.checked ? "Check" : "Uncheck"} ${target}`;
    case "radio":
      return `Choose "${event.parameters.value ?? ""}" in ${target}`;
    case "scroll":
      return `Scroll ${event.parameters.scroll_direction || "down"} to y=${event.parameters.scroll_y ?? 0}px`;
    case "submit":
      return `Submit form (${target})`;
    case "click":
    default:
      return `Click ${target}`;
  }
}

function formatRelativeOffset(startedAtIso: string, eventIso: string): string {
  const start = Date.parse(startedAtIso);
  const current = Date.parse(eventIso);
  if (Number.isNaN(start) || Number.isNaN(current)) return "—";
  const diffSec = Math.max(0, (current - start) / 1000);
  return `+${diffSec.toFixed(1)}s`;
}

export function EventTimeline({
  events,
  startedAt,
  selectedEventId,
  onSelectEvent,
}: {
  events: BrowserEvent[];
  startedAt?: string;
  selectedEventId: string | null;
  onSelectEvent: (eventId: string) => void;
}) {
  if (events.length === 0) {
    return (
      <div className="rounded-panel border border-dashed border-border bg-surface p-8 text-center text-[13px] text-ink-secondary">
        No events recorded in this session.
      </div>
    );
  }

  const baseIso = startedAt || events[0].timestamp;

  function handleKeyDown(e: React.KeyboardEvent<HTMLDivElement>) {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    e.preventDefault();
    const idx = events.findIndex((item) => item.id === selectedEventId);
    const currentIndex = idx >= 0 ? idx : 0;
    const nextIndex =
      e.key === "ArrowDown"
        ? Math.min(events.length - 1, currentIndex + 1)
        : Math.max(0, currentIndex - 1);
    onSelectEvent(events[nextIndex].id);
  }

  return (
    <div
      role="listbox"
      aria-label="Chronological browser events"
      tabIndex={0}
      onKeyDown={handleKeyDown}
      className="overflow-hidden rounded-panel border border-border bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--focus-ring)]"
    >
      <div className="flex items-center justify-between border-b border-border bg-elevated/60 px-4 py-2.5">
        <span className="text-[12px] font-medium text-ink-secondary">
          Chronological Timeline
        </span>
        <span className="font-mono text-[11px] tabular-nums text-ink-muted">
          {events.length} {events.length === 1 ? "event" : "events"}
        </span>
      </div>

      <div className="max-h-[460px] divide-y divide-border overflow-y-auto">
        {events.map((event, index) => {
          const isSelected = event.id === selectedEventId;
          const prevUrl = index > 0 ? events[index - 1].page_url : null;
          const urlChanged = prevUrl !== null && prevUrl !== event.page_url;
          const meta = getEventTypeMeta(event.type);

          return (
            <div key={event.id}>
              {urlChanged ? (
                <div className="flex items-center gap-2 border-b border-border bg-elevated/50 px-4 py-1.5 text-[11px] text-ink-muted">
                  <Globe className="h-3 w-3 shrink-0 text-status-info" aria-hidden="true" />
                  <span className="shrink-0 font-medium text-ink-secondary">URL</span>
                  <ArrowRight className="h-3 w-3 shrink-0" aria-hidden="true" />
                  <span className="truncate font-mono">{event.page_url}</span>
                </div>
              ) : null}

              <button
                type="button"
                role="option"
                aria-selected={isSelected}
                onClick={() => onSelectEvent(event.id)}
                className={cn(
                  "relative flex w-full items-start gap-3 px-4 py-3 text-left transition-surface",
                  isSelected
                    ? "bg-elevated"
                    : "bg-surface hover:bg-hover/60"
                )}
              >
                {isSelected ? (
                  <span
                    aria-hidden="true"
                    className="absolute bottom-0 left-0 top-0 w-[2.5px] bg-accent"
                  />
                ) : null}

                <span className="mt-1 w-6 shrink-0 font-mono text-[11px] font-medium tabular-nums text-ink-muted">
                  {String(event.sequence_number).padStart(2, "0")}
                </span>

                <EventTypeIcon type={event.type} />

                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[12px] font-medium text-ink-secondary">
                      {meta.label}
                    </span>
                    <span className="font-mono text-[11px] tabular-nums text-ink-muted">
                      {formatRelativeOffset(baseIso, event.timestamp)}
                    </span>
                  </div>
                  <p className="mt-0.5 truncate text-[13px] font-medium text-ink-primary">
                    {summarizeEvent(event)}
                  </p>
                  {event.selectors[0] ? (
                    <p className="mt-0.5 truncate font-mono text-[11px] text-ink-muted">
                      {event.selectors[0].type}: {event.selectors[0].value}
                    </p>
                  ) : null}
                </div>
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
