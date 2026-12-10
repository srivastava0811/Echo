import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import RecordingsPage from "@/app/recordings/page";
import * as recordingsService from "@/services/recordings-service";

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

describe("RecordingsPage", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders loading skeletons, retrieved recordings, and filters with no-results state", async () => {
    vi.spyOn(recordingsService, "listRecordings").mockResolvedValue({
      total: 2,
      items: [
        {
          schema_version: "1.0.0",
          id: "rec_abc_01",
          name: "Catalog Search Flow",
          description: null,
          status: "completed",
          authorized_origin: "http://localhost:8080",
          start_url: "http://localhost:8080/",
          created_at: "2026-12-10T10:00:00Z",
          duration_ms: 14000,
          event_count: 4,
        },
        {
          schema_version: "1.0.0",
          id: "rec_abc_02",
          name: "Monitor Category Filter",
          description: null,
          status: "completed",
          authorized_origin: "http://127.0.0.1:8080",
          start_url: "http://127.0.0.1:8080/",
          created_at: "2026-12-10T11:00:00Z",
          duration_ms: 9000,
          event_count: 3,
        },
      ],
    });

    render(<RecordingsPage />);
    expect(screen.getByTestId("recordings-loading")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("Catalog Search Flow")).toBeInTheDocument();
    });
    expect(screen.getByText("Monitor Category Filter")).toBeInTheDocument();

    const searchInput = screen.getByRole("searchbox", { name: /Filter recordings/i });
    fireEvent.change(searchInput, { target: { value: "Monitor" } });
    expect(screen.queryByText("Catalog Search Flow")).not.toBeInTheDocument();
    expect(screen.getByText("Monitor Category Filter")).toBeInTheDocument();

    fireEvent.change(searchInput, { target: { value: "nonexistent" } });
    expect(screen.getByText("No matching recordings")).toBeInTheDocument();
  });

  it("renders empty state when zero recordings exist", async () => {
    vi.spyOn(recordingsService, "listRecordings").mockResolvedValue({
      total: 0,
      items: [],
    });

    render(<RecordingsPage />);
    await waitFor(() => {
      expect(screen.getByText("No recordings found")).toBeInTheDocument();
    });
  });

  it("renders error alert when backend request fails", async () => {
    vi.spyOn(recordingsService, "listRecordings").mockRejectedValue(
      new Error("Backend unreachable")
    );

    render(<RecordingsPage />);
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Backend unreachable");
    });
  });
});
