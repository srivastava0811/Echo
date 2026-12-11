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

describe("AppShell Sidebar collapse & disabled future routes", () => {
  it("renders active Workspace/System links including Workflows and Executions, disabled Analytics, and persists collapse state", () => {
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
    expect(screen.getByRole("link", { name: "Workflows" })).toHaveAttribute(
      "href",
      "/workflows"
    );
    expect(screen.getByRole("link", { name: "Executions" })).toHaveAttribute(
      "href",
      "/executions"
    );
    expect(screen.getByText("Analytics").closest("[aria-disabled='true']")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Collapse sidebar" }));
    expect(window.localStorage.getItem("echo-sidebar-collapsed")).toBe("true");
    expect(screen.getByRole("button", { name: "Expand sidebar" })).toBeInTheDocument();
  });
});
