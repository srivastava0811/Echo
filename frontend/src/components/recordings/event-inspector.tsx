"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { EventTypeIcon, getEventTypeMeta } from "@/components/shared/event-type-icon";
import { Badge } from "@/components/ui/badge";
import { useToast } from "@/components/ui/toast";
import type { BrowserEvent } from "@/types/recording";
import { formatTimestamp } from "@/utils/format";

function extractParameterRows(event: BrowserEvent): Array<{ key: string; value: string }> {
  const rows: Array<{ key: string; value: string }> = [];
  const p = event.parameters;
  if (p.extraction) {
    rows.push({ key: "Confirmed extraction fields", value: Object.entries(p.extraction.field_specs).map(([name, spec]) => `${name} (${spec.type}, ${spec.required ? "required" : "optional"})`).join(", ") });
    rows.push({ key: "Observed collection", value: p.extraction.collection_selector });
  }
  if (event.structural_context) {
    rows.push({ key: "Observed context", value: [event.structural_context.container_tag, event.structural_context.nearby_heading, event.structural_context.child_tags.join(", ")].filter(Boolean).join(" · ") });
  }
  if (p.url) rows.push({ key: "url", value: p.url });
  if (p.value !== undefined && p.value !== null) {
    rows.push({ key: "value", value: p.value });
  }
  if (p.selected_label) {
    rows.push({ key: "selected_label", value: p.selected_label });
  }
  if (p.selected_value) {
    rows.push({ key: "selected_value", value: p.selected_value });
  }
  if (p.checked !== undefined && p.checked !== null) {
    rows.push({ key: "checked", value: String(p.checked) });
  }
  if (p.scroll_x !== undefined && p.scroll_x !== null) {
    rows.push({ key: "scroll_x", value: `${p.scroll_x}px` });
  }
  if (p.scroll_y !== undefined && p.scroll_y !== null) {
    rows.push({
      key: "scroll_y",
      value: `${p.scroll_y}px (${p.scroll_direction || "down"})`,
    });
  }
  if (p.button) rows.push({ key: "button", value: p.button });
  if (p.submit_method) rows.push({ key: "submit_method", value: p.submit_method });
  return rows;
}

export function EventInspector({ event }: { event: BrowserEvent | null }) {
  const { notify } = useToast();
  const [copiedSelectorIndex, setCopiedSelectorIndex] = useState<number | null>(null);

  if (!event) {
    return (
      <div className="rounded-panel border border-border bg-surface p-6 text-[13px] text-ink-secondary">
        Select an event from the timeline to inspect its metadata, selectors, and sanitized
        parameters.
      </div>
    );
  }

  const meta = getEventTypeMeta(event.type);
  const paramRows = extractParameterRows(event);

  async function copySelector(value: string, index: number) {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(value);
      setCopiedSelectorIndex(index);
      notify({ title: "Selector copied", tone: "success" });
      window.setTimeout(() => setCopiedSelectorIndex(null), 1500);
    }
  }

  const elementEntries = event.element
    ? ([
        ["Tag", `<${event.element.tag_name}>`],
        ["Role", event.element.role],
        ["Accessible Name", event.element.accessible_name],
        ["Associated Label", event.element.associated_label],
        ["Test ID", event.element.test_id],
        ["Element ID", event.element.element_id],
        ["Name Attr", event.element.name_attr],
        ["Input Type", event.element.input_type],
        ["Placeholder", event.element.placeholder],
        ["Visible Text", event.element.visible_text],
        ["Surrounding Context", event.element.surrounding_context],
        [
          "Parent",
          event.element.parent
            ? `<${event.element.parent.tag_name}>${event.element.parent.id ? `#${event.element.parent.id}` : ""}`
            : null,
        ],
      ].filter(([, val]) => Boolean(val)) as Array<[string, string]>)
    : [];

  return (
    <aside
      aria-label="Selected event inspector"
      data-testid="event-inspector"
      className="overflow-hidden rounded-panel border border-border bg-surface lg:sticky lg:top-[calc(var(--header-height)+16px)]"
    >
      <div className="flex items-center justify-between gap-3 border-b border-border bg-elevated/60 px-4 py-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <EventTypeIcon type={event.type} />
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="font-mono text-[11px] font-semibold text-ink-muted">
                #{String(event.sequence_number).padStart(2, "0")}
              </span>
              <span className="text-[14px] font-semibold text-ink-primary">
                {meta.label}
              </span>
            </div>
            <p className="truncate font-mono text-[11px] tabular-nums text-ink-muted">
              {formatTimestamp(event.timestamp)}
            </p>
          </div>
        </div>

        {event.semantic_context ? (
          <Badge variant="default" className="max-w-[200px] truncate">
            {event.semantic_context}
          </Badge>
        ) : null}
      </div>

      <div className="divide-y divide-border text-[13px]">
        <section className="space-y-2 p-4">
          <h3 className="text-[12px] font-medium text-ink-secondary">
            Sanitized Parameters
          </h3>
          {paramRows.length > 0 ? (
            <dl className="space-y-1.5 rounded-button border border-border bg-app p-3">
              {paramRows.map((row) => (
                <div
                  key={row.key}
                  className="flex items-start justify-between gap-4 font-mono text-[12px]"
                >
                  <dt className="shrink-0 text-ink-muted">{row.key}</dt>
                  <dd className="break-all text-right text-ink-primary">{row.value}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="text-[12px] text-ink-muted">No action parameters captured.</p>
          )}
        </section>

        <section className="space-y-2 p-4">
          <h3 className="text-[12px] font-medium text-ink-secondary">
            Element Metadata
          </h3>
          {elementEntries.length > 0 ? (
            <dl className="space-y-1.5 rounded-button border border-border bg-app p-3">
              {elementEntries.map(([label, val]) => (
                <div
                  key={label}
                  className="flex items-start justify-between gap-4 text-[12px]"
                >
                  <dt className="shrink-0 text-ink-muted">{label}</dt>
                  <dd className="break-all text-right font-mono text-ink-primary">
                    {val}
                  </dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="text-[12px] text-ink-muted">
              Page-level event without a target DOM element.
            </p>
          )}
        </section>

        <section className="space-y-2 p-4">
          <h3 className="text-[12px] font-medium text-ink-secondary">
            Selector Alternatives ({event.selectors.length})
          </h3>
          {event.selectors.length > 0 ? (
            <ul className="space-y-1.5">
              {event.selectors.map((sel, index) => (
                <li
                  key={`${sel.type}-${index}`}
                  className="flex items-center justify-between gap-2 rounded-button border border-border bg-app px-2.5 py-2"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <Badge variant="secondary" className="font-mono text-[10px]">
                        {sel.type}
                      </Badge>
                      <span className="font-mono text-[11px] tabular-nums text-ink-muted">
                        {Math.round(sel.confidence * 100)}%
                      </span>
                    </div>
                    <p className="mt-1 truncate font-mono text-[12px] text-ink-primary">
                      {sel.value}
                    </p>
                  </div>
                  <button
                    type="button"
                    aria-label={`Copy ${sel.type} selector`}
                    onClick={() => void copySelector(sel.value, index)}
                    className="rounded-button p-1.5 text-ink-muted transition-surface hover:bg-hover hover:text-ink-primary"
                  >
                    {copiedSelectorIndex === index ? (
                      <Check className="h-3.5 w-3.5 text-status-success" />
                    ) : (
                      <Copy className="h-3.5 w-3.5" />
                    )}
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-[12px] text-ink-muted">No element selectors attached.</p>
          )}
        </section>

        <section className="space-y-1.5 p-4">
          <h3 className="text-[12px] font-medium text-ink-secondary">
            Page Context
          </h3>
          {event.page_title ? (
            <p className="text-[12px] font-medium text-ink-primary">{event.page_title}</p>
          ) : null}
          <p className="break-all font-mono text-[12px] text-ink-muted">
            {event.page_url}
          </p>
        </section>
      </div>
    </aside>
  );
}
