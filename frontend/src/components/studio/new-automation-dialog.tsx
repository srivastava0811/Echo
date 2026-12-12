"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ExternalLink,
  FileVideo2,
  Loader2,
  Plus,
  Video,
} from "lucide-react";
import { Button, type ButtonProps } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { FRONTEND_CONFIG } from "@/lib/config";
import { listRecordings } from "@/services/recordings-service";
import type { RecordingSummary } from "@/types/recording";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

export function NewAutomationDialog({
  triggerLabel = "New Automation",
  variant = "default",
  size = "default",
  className,
}: {
  triggerLabel?: string;
  variant?: ButtonProps["variant"];
  size?: ButtonProps["size"];
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [recordings, setRecordings] = useState<RecordingSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let active = true;
    setLoading(true);
    setLoadError(null);
    void listRecordings()
      .then((res) => {
        if (active) setRecordings(res.items.slice(0, 5));
      })
      .catch((err) => {
        if (active) {
          setLoadError(err instanceof Error ? err.message : "Could not load recordings.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [open]);

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button
          variant={variant}
          size={size}
          className={className}
          data-testid="new-automation-btn"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          <span>{triggerLabel}</span>
        </Button>
      </DialogTrigger>

      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>New Automation</DialogTitle>
          <DialogDescription>
            Teach Echo a browser task once with the extension, or build a reusable workflow from an existing demonstration.
          </DialogDescription>
        </DialogHeader>

        <div className="mt-4 space-y-4">
          <section className="rounded-panel border border-border bg-app p-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="flex items-center gap-2 text-[14px] font-semibold text-ink-primary">
                  <Video className="h-4 w-4 text-accent-text" aria-hidden="true" />
                  <span>Option 1 · Record a new demonstration</span>
                </div>
                <p className="text-[12px] text-ink-secondary">
                  Open an authorized site, activate the Echo Recorder extension from your Chrome toolbar, perform the task, and click Stop to submit.
                </p>
              </div>
              <Button size="sm" asChild>
                <a
                  href={FRONTEND_CONFIG.demoCatalogUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <span>Open Demo Catalog</span>
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
              </Button>
            </div>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2.5 text-[11px] text-ink-muted">
              <span>1. Open site · 2. Start Echo extension · 3. Stop &amp; submit recording</span>
              <Link
                href="/settings"
                onClick={() => setOpen(false)}
                className="font-medium text-accent-text hover:underline"
              >
                Extension setup guide
              </Link>
            </div>
          </section>

          <section className="rounded-panel border border-border bg-app p-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-[14px] font-semibold text-ink-primary">
                <FileVideo2 className="h-4 w-4 text-ink-secondary" aria-hidden="true" />
                <span>Option 2 · Build from a recent recording</span>
              </div>
              <Link
                href="/recordings"
                onClick={() => setOpen(false)}
                className="text-[12px] font-medium text-accent-text hover:underline"
              >
                All recordings
              </Link>
            </div>

            {loading ? (
              <div className="mt-3 flex items-center gap-2 py-3 text-[12px] text-ink-muted">
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                <span>Loading saved demonstrations...</span>
              </div>
            ) : loadError ? (
              <p className="mt-3 text-[12px] text-status-error">{loadError}</p>
            ) : recordings.length === 0 ? (
              <p className="mt-3 text-[12px] text-ink-muted">
                No recordings saved yet. Record your first demonstration above to generate an automation.
              </p>
            ) : (
              <div className="mt-3 divide-y divide-border overflow-hidden rounded-button border border-border bg-surface">
                {recordings.map((rec) => {
                  let host = rec.authorized_origin;
                  try {
                    host = new URL(rec.authorized_origin).host;
                  } catch {
                    // keep origin string
                  }
                  return (
                    <Link
                      key={rec.id}
                      href={`/recordings/${encodeURIComponent(rec.id)}?action=build`}
                      onClick={() => setOpen(false)}
                      className="flex items-center justify-between gap-3 px-3.5 py-2.5 transition-surface hover:bg-hover"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-[13px] font-medium text-ink-primary">
                          {rec.name}
                        </p>
                        <p className="text-[11px] text-ink-muted">
                          {host} · {rec.event_count} actions · {formatDurationMs(rec.duration_ms)} ·{" "}
                          {formatTimestamp(rec.created_at)}
                        </p>
                      </div>
                      <span className="inline-flex shrink-0 items-center gap-1 text-[12px] font-medium text-accent-text">
                        <span>Create Workflow</span>
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </span>
                    </Link>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      </DialogContent>
    </Dialog>
  );
}
