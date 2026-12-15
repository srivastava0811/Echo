"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Bell,
  CheckCheck,
  CheckCircle2,
  ExternalLink,
  Info,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { notificationsService } from "@/services/notifications-service";
import type { NotificationRecord, NotificationSeverity } from "@/types/phase4";
import { formatTimestamp } from "@/utils/format";

function SeverityIcon({ severity }: { severity: NotificationSeverity }) {
  if (severity === "success") {
    return <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-success" aria-hidden="true" />;
  }
  if (severity === "warning") {
    return <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-status-warning" aria-hidden="true" />;
  }
  if (severity === "error") {
    return <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-status-error" aria-hidden="true" />;
  }
  return <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent-text" aria-hidden="true" />;
}

export function NotificationCenterView() {
  const [items, setItems] = useState<NotificationRecord[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [typeFilter, setTypeFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await notificationsService.list({
        unread_only: unreadOnly,
        notification_type: typeFilter === "all" ? undefined : typeFilter,
        limit: 100,
      });
      setItems(res.items);
      setUnreadCount(res.unread_count);
    } finally {
      setLoading(false);
    }
  }, [typeFilter, unreadOnly]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleMarkRead(id: string) {
    await notificationsService.markRead(id);
    setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    setUnreadCount((c) => Math.max(0, c - 1));
  }

  async function handleMarkAll() {
    await notificationsService.markAllRead();
    setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnreadCount(0);
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-5">
        <div>
          <h1 className="text-[28px] font-semibold leading-9 tracking-[-0.02em] text-ink-primary">
            Notifications
          </h1>
          <p className="mt-1 text-[14px] text-ink-secondary">
            Meaningful discoveries, threshold triggers, and monitor alerts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => void load()}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Refresh</span>
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={unreadCount === 0}
            onClick={() => void handleMarkAll()}
          >
            <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Mark all read ({unreadCount})</span>
          </Button>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setUnreadOnly(false)}
            className={`rounded-button px-3 py-1.5 text-[13px] font-medium transition-surface ${
              !unreadOnly
                ? "bg-surface text-ink-primary border border-border"
                : "text-ink-secondary hover:text-ink-primary"
            }`}
          >
            All notifications
          </button>
          <button
            type="button"
            onClick={() => setUnreadOnly(true)}
            className={`rounded-button px-3 py-1.5 text-[13px] font-medium transition-surface ${
              unreadOnly
                ? "bg-surface text-ink-primary border border-border"
                : "text-ink-secondary hover:text-ink-primary"
            }`}
          >
            Unread ({unreadCount})
          </button>
        </div>

        <select
          aria-label="Filter notification type"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="h-9 rounded-button border border-border bg-surface px-3 text-[13px] text-ink-primary"
        >
          <option value="all">All types</option>
          <option value="new_information_discovered">New information</option>
          <option value="tracked_value_changed">Tracked value changed</option>
          <option value="threshold_condition_satisfied">Threshold matched</option>
          <option value="execution_failed">Execution failed</option>
          <option value="human_approval_required">Approval required</option>
          <option value="monitor_auto_paused">Monitor auto-paused</option>
          <option value="workflow_review_required">Workflow review required</option>
        </select>
      </div>

      {loading ? (
        <div className="rounded-panel border border-border bg-surface p-6 text-[13px] text-ink-muted">
          Loading notifications...
        </div>
      ) : items.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-panel border border-dashed border-border bg-surface p-10 text-center">
          <Bell className="h-8 w-8 text-ink-muted" aria-hidden="true" />
          <p className="mt-3 text-[15px] font-semibold text-ink-primary">
            {unreadOnly ? "No unread notifications" : "No notifications yet"}
          </p>
          <p className="mt-1 max-w-md text-[13px] text-ink-secondary">
            Echo stays quiet for routine unchanged runs and alerts you when discoveries or failures occur.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface">
          {items.map((ntf) => (
            <li
              key={ntf.id}
              className={`flex flex-col justify-between gap-3 px-5 py-4 sm:flex-row sm:items-start ${
                ntf.is_read ? "" : "bg-[var(--accent-subtle)]/35"
              }`}
            >
              <div className="flex items-start gap-3">
                <SeverityIcon severity={ntf.severity} />
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[14.5px] font-semibold text-ink-primary">
                      {ntf.title}
                    </span>
                    {!ntf.is_read ? <Badge variant="default">Unread</Badge> : null}
                  </div>
                  <p className="text-[13.5px] text-ink-secondary">{ntf.description}</p>
                  <p className="text-[12px] text-ink-muted tabular-nums">
                    {formatTimestamp(ntf.created_at)}
                  </p>
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-2">
                {!ntf.is_read ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => void handleMarkRead(ntf.id)}
                  >
                    Mark read
                  </Button>
                ) : null}
                <Button size="sm" variant="outline" asChild>
                  <Link href={ntf.destination_path} onClick={() => !ntf.is_read && void handleMarkRead(ntf.id)}>
                    <span>Inspect</span>
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
