"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Bell,
  CheckCheck,
  CheckCircle2,
  ExternalLink,
  Info,
  XCircle,
} from "lucide-react";
import { notificationsService } from "@/services/notifications-service";
import type { NotificationRecord, NotificationSeverity } from "@/types/phase4";
import { formatTimestamp } from "@/utils/format";

function SeverityIcon({ severity }: { severity: NotificationSeverity }) {
  if (severity === "success") {
    return <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-status-success" aria-hidden="true" />;
  }
  if (severity === "warning") {
    return <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-status-warning" aria-hidden="true" />;
  }
  if (severity === "error") {
    return <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-status-error" aria-hidden="true" />;
  }
  return <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent-text" aria-hidden="true" />;
}

export function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [recent, setRecent] = useState<NotificationRecord[]>([]);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const loadUnread = useCallback(async () => {
    try {
      const res = await notificationsService.unreadCount();
      setUnreadCount(res.unread_count);
    } catch {
      // Backend offline — fail silently without polluting header
    }
  }, []);

  const loadDropdown = useCallback(async () => {
    try {
      const res = await notificationsService.list({ limit: 8 });
      setRecent(res.items);
      setUnreadCount(res.unread_count);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    void loadUnread();
    const timer = window.setInterval(() => void loadUnread(), 25000);
    return () => window.clearInterval(timer);
  }, [loadUnread]);

  useEffect(() => {
    if (!open) return;
    void loadDropdown();
    const handleClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", handleClick);
    window.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleClick);
      window.removeEventListener("keydown", handleEsc);
    };
  }, [loadDropdown, open]);

  async function handleMarkRead(ntf: NotificationRecord) {
    if (!ntf.is_read) {
      try {
        await notificationsService.markRead(ntf.id);
        setRecent((prev) =>
          prev.map((item) => (item.id === ntf.id ? { ...item, is_read: true } : item))
        );
        setUnreadCount((c) => Math.max(0, c - 1));
      } catch {
        // ignore
      }
    }
    setOpen(false);
  }

  async function handleMarkAllRead() {
    try {
      await notificationsService.markAllRead();
      setRecent((prev) => prev.map((item) => ({ ...item, is_read: true })));
      setUnreadCount(0);
    } catch {
      // ignore
    }
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-label={`Notifications (${unreadCount} unread)`}
        aria-expanded={open}
        data-testid="notification-bell-btn"
        onClick={() => setOpen((prev) => !prev)}
        className="relative inline-flex h-8 w-8 items-center justify-center rounded-button border border-border bg-surface text-ink-secondary transition-surface hover:bg-hover hover:text-ink-primary"
      >
        <Bell className="h-4 w-4" aria-hidden="true" />
        {unreadCount > 0 ? (
          <span
            data-testid="notification-unread-badge"
            className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-semibold tabular-nums text-white"
          >
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        ) : null}
      </button>

      {open ? (
        <div
          role="dialog"
          aria-label="Recent notifications"
          data-testid="notification-dropdown"
          className="glass-surface absolute right-0 top-10 z-50 w-80 overflow-hidden rounded-panel border border-strong bg-surface/95 shadow-2xl sm:w-96"
        >
          <div className="flex items-center justify-between border-b border-border px-4 py-2.5">
            <span className="text-[13px] font-semibold text-ink-primary">
              Notifications{unreadCount > 0 ? ` (${unreadCount})` : ""}
            </span>
            <div className="flex items-center gap-2">
              {unreadCount > 0 ? (
                <button
                  type="button"
                  onClick={() => void handleMarkAllRead()}
                  className="inline-flex items-center gap-1 text-[11.5px] font-medium text-accent-text hover:underline"
                >
                  <CheckCheck className="h-3 w-3" aria-hidden="true" />
                  <span>Mark all read</span>
                </button>
              ) : null}
              <Link
                href="/notifications"
                onClick={() => setOpen(false)}
                className="text-[11.5px] font-medium text-ink-secondary hover:text-ink-primary hover:underline"
              >
                View all
              </Link>
            </div>
          </div>

          {recent.length === 0 ? (
            <div className="px-4 py-6 text-center text-[12.5px] text-ink-muted">
              No notifications yet. Echo notifies you when monitors detect changes or need attention.
            </div>
          ) : (
            <ul className="max-h-80 divide-y divide-border overflow-y-auto">
              {recent.map((ntf) => (
                <li
                  key={ntf.id}
                  className={ntf.is_read ? "bg-transparent" : "bg-[var(--accent-subtle)]/50"}
                >
                  <Link
                    href={ntf.destination_path}
                    onClick={() => void handleMarkRead(ntf)}
                    className="flex items-start gap-2.5 px-4 py-3 text-left transition-surface hover:bg-hover"
                  >
                    <SeverityIcon severity={ntf.severity} />
                    <div className="min-w-0 flex-1 space-y-0.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-[12.5px] font-semibold text-ink-primary">
                          {ntf.title}
                        </span>
                        {!ntf.is_read ? (
                          <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
                        ) : null}
                      </div>
                      <p className="line-clamp-2 text-[12px] text-ink-secondary">
                        {ntf.description}
                      </p>
                      <div className="flex items-center justify-between pt-0.5 text-[11px] text-ink-muted">
                        <span>{formatTimestamp(ntf.created_at)}</span>
                        <span className="inline-flex items-center gap-0.5 text-accent-text">
                          Open <ExternalLink className="h-2.5 w-2.5" aria-hidden="true" />
                        </span>
                      </div>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}
