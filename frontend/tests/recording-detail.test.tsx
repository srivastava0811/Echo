import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RecordingDetailView } from "@/components/recordings/recording-detail-view";
import * as recordingsService from "@/services/recordings-service";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
  useParams: () => ({ id: "rec_detail_01" }),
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

describe("RecordingDetailView", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    pushMock.mockReset();
  });

  it("renders split-panel timeline & inspector, JSON viewer, and supports deletion", async () => {
    vi.spyOn(recordingsService, "getRecordingById").mockResolvedValue({
      schema_version: "1.0.0",
      id: "rec_detail_01",
      name: "Search & Filter Demo",
      description: "Verifies split-panel inspector rendering",
      status: "completed",
      authorized_origin: "http://localhost:8080",
      start_url: "http://localhost:8080/",
      started_at: "2026-12-10T10:00:00Z",
      completed_at: "2026-12-10T10:00:10Z",
      created_at: "2026-12-10T10:00:11Z",
      duration_ms: 10000,
      event_count: 2,
      processing_stats: {
        received_events: 3,
        normalized_events: 3,
        filtered_events: 2,
        redacted_fields: 0,
        dropped_sensitive_events: 1,
      },
      events: [
        {
          id: "evt_001",
          recording_id: "rec_detail_01",
          sequence_number: 1,
          timestamp: "2026-12-10T10:00:04Z",
          type: "input",
          page_url: "http://localhost:8080/",
          page_title: "Echo Demo",
          element: {
            tag_name: "input",
            element_id: "product-search",
            role: "searchbox",
            accessible_name: "Search products",
            test_id: "product-search-input",
            selectors: [],
          },
          selectors: [{ type: "test_id", value: "product-search-input", confidence: 0.98 }],
          parameters: { value: "Laptop" },
          semantic_context: "Entered product query",
        },
        {
          id: "evt_002",
          recording_id: "rec_detail_01",
          sequence_number: 2,
          timestamp: "2026-12-10T10:00:07Z",
          type: "click",
          page_url: "http://localhost:8080/",
          page_title: "Echo Demo",
          element: {
            tag_name: "button",
            element_id: "search-submit-btn",
            role: "button",
            accessible_name: "Search",
            test_id: "product-search-submit",
            selectors: [],
          },
          selectors: [{ type: "test_id", value: "product-search-submit", confidence: 0.98 }],
          parameters: { button: "left" },
          semantic_context: "Submitted product search",
        },
      ],
    });

    const deleteSpy = vi
      .spyOn(recordingsService, "deleteRecordingById")
      .mockResolvedValue();

    render(<RecordingDetailView recordingId="rec_detail_01" />);

    await waitFor(() => {
      expect(screen.getByText("Search & Filter Demo")).toBeInTheDocument();
    });
    expect(screen.getByTestId("studio-stage-indicator")).toBeInTheDocument();
    expect(screen.getByTestId("generate-workflow-btn")).toHaveTextContent("Create Workflow");

    // Event #1 should be selected initially inside the EventInspector
    const inspector = screen.getByTestId("event-inspector");
    expect(inspector).toHaveTextContent("Entered product query");
    expect(inspector).toHaveTextContent("Laptop");

    // Clicking event #2 updates the right-hand EventInspector
    fireEvent.click(screen.getByRole("option", { name: /Click Search/i }));
    expect(inspector).toHaveTextContent("Submitted product search");
    expect(inspector).toHaveTextContent("product-search-submit");

    // Switch to Structured JSON tab
    const jsonTab = screen.getByRole("tab", { name: /Structured JSON/i });
    fireEvent.mouseDown(jsonTab, { button: 0, ctrlKey: false });
    fireEvent.click(jsonTab);
    expect(await screen.findByText(/Structured RecordingSession JSON/i)).toBeInTheDocument();

    // Delete flow
    fireEvent.click(screen.getByRole("button", { name: /Delete Recording/i }));
    fireEvent.click(await screen.findByRole("button", { name: /Confirm Delete/i }));

    await waitFor(() => {
      expect(deleteSpy).toHaveBeenCalledWith("rec_detail_01");
      expect(pushMock).toHaveBeenCalledWith("/recordings");
    });
  });
});
