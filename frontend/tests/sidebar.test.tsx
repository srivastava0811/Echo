import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "@/components/layout/app-shell";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...props
  }: {
    href: string;
    children: React.ReactNode;
  }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("@/services/health-service", () => ({
  getBackendHealth: vi.fn().mockRejectedValue(new Error("Offline")),
}));

vi.mock("@/services/notifications-service", () => ({
  notificationsService: {
    unreadCount: vi.fn().mockResolvedValue({ unread_count: 0 }),
    list: vi.fn().mockResolvedValue({ items: [], total: 0, unread_count: 0 }),
    markRead: vi.fn(),
    markAllRead: vi.fn(),
  },
}));

describe("AppShell Sidebar navigation & Obsidian Studio labels", () => {
  it("renders functional Workspace/System links, omits dev phase labels, and persists collapse state", () => {
    window.localStorage.clear();
    render(
      <AppShell>
        <div>Child content</div>
      </AppShell>
    );

    expect(screen.getByRole("link", { name: "Overview" })).toHaveAttribute(
      "aria-current",
      "page"
    );
    expect(screen.getByRole("link", { name: "Recordings" })).toHaveAttribute(
      "href",
      "/recordings"
    );
    expect(screen.getByRole("link", { name: "Workflows" })).toHaveAttribute(
      "href",
      "/workflows"
    );
    expect(screen.getByRole("link", { name: "Monitoring" })).toHaveAttribute(
      "href",
      "/monitoring"
    );
    expect(screen.getByRole("link", { name: "Executions" })).toHaveAttribute(
      "href",
      "/executions"
    );
    expect(screen.getByRole("link", { name: "Analytics" })).toHaveAttribute(
      "href",
      "/analytics"
    );
    expect(screen.getByRole("link", { name: "Settings" })).toHaveAttribute(
      "href",
      "/settings"
    );

    expect(screen.queryByText(/Phase 1\.5/i)).not.toBeInTheDocument();
    expect(screen.getByText("Echo Studio")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Collapse sidebar" }));
    expect(window.localStorage.getItem("echo-sidebar-collapsed")).toBe("true");
    expect(screen.getByRole("button", { name: "Expand sidebar" })).toBeInTheDocument();
  });
});
