import {
  ArrowUpDown,
  CheckSquare,
  CircleDot,
  Globe,
  ListFilter,
  MousePointerClick,
  Send,
  TextCursorInput,
} from "lucide-react";
import type { BrowserEventType } from "@/types/recording";
import { cn } from "@/lib/utils";

const EVENT_TYPE_META: Record<
  BrowserEventType,
  {
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    toneClass: string;
  }
> = {
  extract: { label: "Extract Data", icon: ListFilter, toneClass: "text-status-success bg-surface border-border" },
  navigate: {
    label: "Navigate",
    icon: Globe,
    toneClass: "text-status-info bg-[var(--status-info-bg)] border-[var(--status-info-border)]",
  },
  click: {
    label: "Click",
    icon: MousePointerClick,
    toneClass: "text-accent-text bg-[var(--accent-subtle-bg)] border-[var(--accent-subtle-border)]",
  },
  input: {
    label: "Text Input",
    icon: TextCursorInput,
    toneClass: "text-ink-primary bg-elevated border-border",
  },
  select: {
    label: "Select",
    icon: ListFilter,
    toneClass: "text-ink-primary bg-elevated border-border",
  },
  checkbox: {
    label: "Checkbox",
    icon: CheckSquare,
    toneClass: "text-ink-primary bg-elevated border-border",
  },
  radio: {
    label: "Radio",
    icon: CircleDot,
    toneClass: "text-ink-primary bg-elevated border-border",
  },
  submit: {
    label: "Submit",
    icon: Send,
    toneClass: "text-status-success bg-[var(--status-success-bg)] border-[var(--status-success-border)]",
  },
  scroll: {
    label: "Scroll",
    icon: ArrowUpDown,
    toneClass: "text-ink-secondary bg-elevated border-border",
  },
};

export function getEventTypeMeta(type: BrowserEventType) {
  return EVENT_TYPE_META[type] || EVENT_TYPE_META.click;
}

export function EventTypeIcon({
  type,
  className,
}: {
  type: BrowserEventType;
  className?: string;
}) {
  const meta = getEventTypeMeta(type);
  const Icon = meta.icon;
  return (
    <span
      className={cn(
        "inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-button border",
        meta.toneClass,
        className
      )}
      aria-hidden="true"
    >
      <Icon className="h-3.5 w-3.5" />
    </span>
  );
}
