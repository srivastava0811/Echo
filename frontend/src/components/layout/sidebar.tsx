"use client";

import { useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  FileVideo2,
  GitBranch,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  X,
} from "lucide-react";
import { EchoLogo } from "@/components/branding/echo-logo";
import { Tooltip } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { useUiStore } from "@/stores/ui-store";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  disabled?: boolean;
  phaseBadge?: string;
}

const WORKSPACE_ITEMS: NavItem[] = [
  { label: "Overview", href: "/", icon: LayoutDashboard },
  { label: "Recordings", href: "/recordings", icon: FileVideo2 },
  {
    label: "Workflows",
    href: "#workflows",
    icon: GitBranch,
    disabled: true,
    phaseBadge: "Phase 2",
  },
  {
    label: "Executions",
    href: "#executions",
    icon: Activity,
    disabled: true,
    phaseBadge: "Phase 3",
  },
  {
    label: "Analytics",
    href: "#analytics",
    icon: BarChart3,
    disabled: true,
    phaseBadge: "Phase 3",
  },
];

const SYSTEM_ITEMS: NavItem[] = [
  { label: "Settings", href: "/settings", icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();
  const {
    mobileNavOpen,
    setMobileNavOpen,
    sidebarCollapsed,
    toggleSidebarCollapsed,
  } = useUiStore();

  useEffect(() => {
    if (!mobileNavOpen) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMobileNavOpen(false);
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [mobileNavOpen, setMobileNavOpen]);

  const renderSection = (
    title: string,
    items: NavItem[],
    isCollapsed: boolean
  ) => (
    <div>
      {!isCollapsed ? (
        <p className="mb-1.5 px-2.5 text-[11px] font-medium tracking-wide text-ink-muted">
          {title}
        </p>
      ) : (
        <div className="my-2 border-t border-border" aria-hidden="true" />
      )}

      <ul className="space-y-0.5">
        {items.map((item) => {
          const Icon = item.icon;
          if (item.disabled) {
            const disabledRow = (
              <div
                aria-disabled="true"
                className={cn(
                  "flex cursor-not-allowed items-center rounded-button text-[13px] font-medium text-ink-muted opacity-70",
                  isCollapsed
                    ? "h-9 justify-center px-0"
                    : "h-9 justify-between px-2.5"
                )}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
                  {!isCollapsed ? <span>{item.label}</span> : null}
                </span>
                {!isCollapsed && item.phaseBadge ? (
                  <span className="rounded bg-elevated px-1.5 py-0.5 text-[10px] font-medium text-ink-muted">
                    {item.phaseBadge}
                  </span>
                ) : null}
              </div>
            );

            return (
              <li key={item.label}>
                <Tooltip
                  label={`${item.label} (${item.phaseBadge ?? "Planned"})`}
                  disabled={!isCollapsed}
                >
                  {disabledRow}
                </Tooltip>
              </li>
            );
          }

          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname === item.href || pathname.startsWith(`${item.href}/`);

          const linkEl = (
            <Link
              href={item.href}
              aria-current={isActive ? "page" : undefined}
              onClick={() => setMobileNavOpen(false)}
              className={cn(
                "relative flex h-9 items-center rounded-button text-[13px] font-medium transition-surface",
                isCollapsed ? "w-full justify-center px-0" : "gap-2.5 px-2.5",
                isActive
                  ? "bg-elevated text-ink-primary"
                  : "text-ink-secondary hover:bg-hover hover:text-ink-primary"
              )}
            >
              {isActive ? (
                <span
                  aria-hidden="true"
                  className="absolute left-0 top-1.5 bottom-1.5 w-[2.5px] rounded-r bg-accent"
                />
              ) : null}
              <Icon
                className={cn(
                  "h-[18px] w-[18px] shrink-0",
                  isActive ? "text-accent-text" : "text-ink-secondary"
                )}
                aria-hidden="true"
              />
              {!isCollapsed ? <span>{item.label}</span> : null}
            </Link>
          );

          return (
            <li key={item.href}>
              <Tooltip label={item.label} disabled={!isCollapsed}>
                <div className="w-full">{linkEl}</div>
              </Tooltip>
            </li>
          );
        })}
      </ul>
    </div>
  );

  const renderBody = (isCollapsed: boolean, isMobile = false) => (
    <div className="flex h-full flex-col justify-between p-3">
      <div className="space-y-5">
        <div
          className={cn(
            "flex h-9 items-center",
            isCollapsed ? "justify-center" : "justify-between px-1.5"
          )}
        >
          <Link
            href="/"
            aria-label="Echo Home"
            onClick={() => setMobileNavOpen(false)}
            className="flex items-center"
          >
            <EchoLogo showWordmark={!isCollapsed} size="md" />
          </Link>

          {isMobile ? (
            <button
              type="button"
              aria-label="Close navigation"
              onClick={() => setMobileNavOpen(false)}
              className="rounded-button p-1.5 text-ink-secondary transition-surface hover:bg-hover hover:text-ink-primary"
            >
              <X className="h-4 w-4" />
            </button>
          ) : !isCollapsed ? (
            <button
              type="button"
              aria-label="Collapse sidebar"
              onClick={toggleSidebarCollapsed}
              className="rounded-button p-1.5 text-ink-muted transition-surface hover:bg-hover hover:text-ink-primary"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          ) : null}
        </div>

        <nav className="space-y-5" aria-label="Main navigation">
          {renderSection("Workspace", WORKSPACE_ITEMS, isCollapsed)}
          {renderSection("System", SYSTEM_ITEMS, isCollapsed)}
        </nav>
      </div>

      <div className="space-y-2 border-t border-border pt-3">
        {!isMobile && isCollapsed ? (
          <Tooltip label="Expand sidebar">
            <button
              type="button"
              aria-label="Expand sidebar"
              onClick={toggleSidebarCollapsed}
              className="flex h-8 w-full items-center justify-center rounded-button text-ink-muted transition-surface hover:bg-hover hover:text-ink-primary"
            >
              <PanelLeftOpen className="h-4 w-4" />
            </button>
          </Tooltip>
        ) : (
          <div className="px-2 py-1 text-[11px] text-ink-muted">
            <span className="font-medium text-ink-secondary">Phase 1.5</span>
            <span className="mx-1.5">·</span>
            <span>Local Recording</span>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      <aside
        data-collapsed={sidebarCollapsed ? "true" : "false"}
        className={cn(
          "transition-sidebar hidden shrink-0 border-r border-border bg-sidebar md:block",
          sidebarCollapsed
            ? "w-[var(--sidebar-width-collapsed)]"
            : "w-[var(--sidebar-width-expanded)]"
        )}
      >
        {renderBody(sidebarCollapsed, false)}
      </aside>

      {mobileNavOpen ? (
        <div className="fixed inset-0 z-[var(--z-drawer)] flex md:hidden">
          <div
            className="fixed inset-0 bg-[var(--backdrop-scrim)] backdrop-blur-sm"
            onClick={() => setMobileNavOpen(false)}
          />
          <aside className="relative z-10 w-[var(--sidebar-width-expanded)] border-r border-border bg-sidebar">
            {renderBody(false, true)}
          </aside>
        </div>
      ) : null}
    </>
  );
}
