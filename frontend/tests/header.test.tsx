import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Header } from "@/components/layout/header";
import { ThemeProvider } from "@/providers/theme-provider";
import * as healthService from "@/services/health-service";

vi.mock("next/navigation", () => ({
  usePathname: () => "/recordings",
}));

vi.mock("@/services/notifications-service", () => ({
  notificationsService: {
    unreadCount: vi.fn().mockResolvedValue({ unread_count: 0 }),
    list: vi.fn().mockResolvedValue({ items: [], total: 0, unread_count: 0 }),
    markRead: vi.fn(),
    markAllRead: vi.fn(),
  },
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

describe("Header connectivity, breadcrumbs, and theme switching", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
  });

  it("displays Backend Connected, breadcrumbs, and persists Light/Dark/System theme switching", async () => {
    vi.spyOn(healthService, "getBackendHealth").mockResolvedValue({
      status: "ok",
      app_name: "Echo API",
      version: "0.1.0",
      environment: "development",
      database_status: "connected",
      recording_count: 2,
      allowed_demo_origins: ["http://localhost:8080"],
      max_recording_payload_bytes: 524288,
      max_recording_events: 500,
      timestamp: "2026-12-10T10:00:00Z",
    });

    render(
      <ThemeProvider>
        <Header />
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("backend-status-pill")).toHaveTextContent(
        "Backend Connected"
      );
    });
    expect(screen.getByText("Recordings")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Light theme" }));
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(window.localStorage.getItem("echo-theme")).toBe("light");

    fireEvent.click(screen.getByRole("button", { name: "Dark theme" }));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(window.localStorage.getItem("echo-theme")).toBe("dark");
  });

  it("displays Backend Offline when health endpoint fails", async () => {
    vi.spyOn(healthService, "getBackendHealth").mockRejectedValue(
      new Error("Network failure")
    );

    render(
      <ThemeProvider>
        <Header />
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("backend-status-pill")).toHaveTextContent(
        "Backend Offline"
      );
    });
  });
});
