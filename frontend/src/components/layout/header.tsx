"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  CheckCircle2,
  Menu,
  Monitor,
  Moon,
  RefreshCw,
  Settings,
  Sun,
  WifiOff,
} from "lucide-react";
import { Breadcrumbs, type BreadcrumbSegment } from "@/components/shared/breadcrumbs";
import { NotificationBell } from "@/components/notifications/notification-bell";
import { Tooltip } from "@/components/ui/tooltip";
import { useHealth } from "@/hooks/use-health";
import { cn } from "@/lib/utils";
import { type ThemePreference, useTheme } from "@/providers/theme-provider";
import { useUiStore } from "@/stores/ui-store";

function buildBreadcrumbs(pathname: string): BreadcrumbSegment[] {
  if (pathname === "/") {
    return [{ label: "Workspace" }, { label: "Overview" }];
  }
  if (pathname === "/recordings") {
    return [{ label: "Workspace" }, { label: "Recordings" }];
  }
  if (pathname.startsWith("/recordings/")) {
    const rawId = pathname.slice("/recordings/".length);
    return [
      { label: "Workspace" },
      { label: "Recordings", href: "/recordings" },
      { label: decodeURIComponent(rawId) },
    ];
  }
  if (pathname === "/workflows") {
    return [{ label: "Workspace" }, { label: "Workflows" }];
  }
  if (pathname.startsWith("/workflows/")) {
    const rawId = pathname.slice("/workflows/".length);
    return [
      { label: "Workspace" },
      { label: "Workflows", href: "/workflows" },
      { label: decodeURIComponent(rawId) },
    ];
  }
  if (pathname === "/executions") {
    return [{ label: "Workspace" }, { label: "Executions" }];
  }
  if (pathname.startsWith("/executions/")) {
    const rawId = pathname.slice("/executions/".length);
    return [
      { label: "Workspace" },
      { label: "Executions", href: "/executions" },
      { label: decodeURIComponent(rawId) },
    ];
  }
  if (pathname === "/monitoring") {
    return [{ label: "Workspace" }, { label: "Monitoring" }];
  }
  if (pathname.startsWith("/monitoring/")) {
    const rawId = pathname.slice("/monitoring/".length);
    return [
      { label: "Workspace" },
      { label: "Monitoring", href: "/monitoring" },
      { label: decodeURIComponent(rawId) },
    ];
  }
  if (pathname === "/notifications") {
    return [{ label: "Workspace" }, { label: "Notifications" }];
  }
  if (pathname === "/analytics") {
    return [{ label: "Workspace" }, { label: "Analytics" }];
  }
  if (pathname === "/settings") {
    return [{ label: "System" }, { label: "Settings" }];
  }
  return [{ label: "Workspace" }];
}

const THEME_OPTIONS: Array<{
  value: ThemePreference;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
];

export function Header() {
  const pathname = usePathname() || "/";
  const { setMobileNavOpen } = useUiStore();
  const { health, loading, refresh } = useHealth(30000);
  const { theme, setTheme } = useTheme();

  const isConnected = health?.status === "ok";
  const segments = buildBreadcrumbs(pathname);

  return (
    <header className="glass-header sticky top-0 z-[var(--z-header)] flex h-[var(--header-height)] items-center justify-between gap-4 border-b border-border px-4 sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          aria-label="Open navigation"
          onClick={() => setMobileNavOpen(true)}
          className="rounded-button p-1.5 text-ink-secondary transition-surface hover:bg-hover hover:text-ink-primary md:hidden"
        >
          <Menu className="h-[18px] w-[18px]" />
        </button>
        <Breadcrumbs segments={segments} />
      </div>

      <div className="flex shrink-0 items-center gap-2.5">
        <Tooltip label="Click to re-check backend API health" side="bottom">
          <button
            type="button"
            onClick={() => void refresh()}
            data-testid="backend-status-pill"
            className={cn(
              "inline-flex h-8 items-center gap-1.5 rounded-button border px-2.5 text-[12px] font-medium transition-surface",
              loading
                ? "border-border bg-surface text-ink-secondary"
                : isConnected
                  ? "border-[var(--status-success-border)] bg-[var(--status-success-bg)] text-[var(--status-success)]"
                  : "border-[var(--status-error-border)] bg-[var(--status-error-bg)] text-[var(--status-error)]"
            )}
          >
            {loading ? (
              <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : isConnected ? (
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span className="hidden sm:inline">
              {loading
                ? "Checking..."
                : isConnected
                  ? "Backend Connected"
                  : "Backend Offline"}
            </span>
          </button>
        </Tooltip>

        <div
          role="group"
          aria-label="Theme mode"
          className="inline-flex h-8 items-center rounded-button border border-border bg-elevated p-0.5"
        >
          {THEME_OPTIONS.map((opt) => {
            const Icon = opt.icon;
            const active = theme === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                aria-label={`${opt.label} theme`}
                aria-pressed={active}
                onClick={() => setTheme(opt.value)}
                className={cn(
                  "inline-flex h-[26px] items-center gap-1 rounded-[4px] px-2 text-[11px] font-medium transition-surface",
                  active
                    ? "bg-surface text-ink-primary shadow-sm"
                    : "text-ink-muted hover:text-ink-primary"
                )}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden lg:inline">{opt.label}</span>
              </button>
            );
          })}
        </div>

        <NotificationBell />

        {pathname !== "/settings" ? (
          <Tooltip label="Settings" side="bottom">
            <Link
              href="/settings"
              aria-label="Open settings"
              className="inline-flex h-8 w-8 items-center justify-center rounded-button border border-border bg-surface text-ink-secondary transition-surface hover:bg-hover hover:text-ink-primary"
            >
              <Settings className="h-4 w-4" aria-hidden="true" />
            </Link>
          </Tooltip>
        ) : null}
      </div>
    </header>
  );
}
