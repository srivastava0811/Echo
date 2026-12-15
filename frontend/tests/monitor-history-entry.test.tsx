import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MonitorHistoryEntry } from "@/components/monitoring/monitor-history-entry";
import { executionsService } from "@/services/executions-service";
import type { ExecutionSummaryItem } from "@/types/execution";
import type { SnapshotComparisonResult } from "@/types/phase3";

afterEach(() => vi.restoreAllMocks());
const item: ExecutionSummaryItem = {
  execution_id: "changed_run", run_id: "changed_run", workflow_id: "wf", workflow_name: "Watch", workflow_version: 1,
  trigger_type: "recurring_interval", execution_mode: "headless", status: "completed", started_at: "2026-12-15T20:00:00Z",
  duration_ms: 1000, completed_step_count: 2, total_steps: 2, output_count: 1,
  change_summary: { state: "changed", added: 0, modified: 1, removed: 0, baseline_execution_id: "previous_run" },
};
const comparison: SnapshotComparisonResult = {
  compatible: true, current_execution_id: "changed_run", baseline_execution_id: "previous_run", added: [], removed: [],
  modified: [{ record_key: "DEMO", change_type: "modified", field_diffs: [{ field: "price", previous_value: 10, current_value: 12, numeric_delta: 2 }] }],
  unchanged_count: 3, summary_text: "One price changed.",
};

it("marks changed runs and lazily expands their own before/after comparison, preserving it across polling", async () => {
  const get = vi.spyOn(executionsService, "getComparison").mockResolvedValue(comparison);
  const view = render(<MonitorHistoryEntry item={item} />);
  expect(get).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "1 change" }));
  await waitFor(() => expect(screen.getByText("DEMO")).toBeInTheDocument());
  expect(get).toHaveBeenCalledWith("changed_run");
  const panel = screen.getByTestId("historical-comparison-panel");
  expect(within(panel).getByText("10")).toBeInTheDocument();
  expect(within(panel).getByText("12")).toBeInTheDocument();
  expect(within(panel).getByRole("link", { name: "View previous run" })).toHaveAttribute("href", "/executions/previous_run");
  view.rerender(<MonitorHistoryEntry item={{ ...item }} />);
  expect(screen.getByRole("button", { name: "1 change" })).toHaveAttribute("aria-expanded", "true");
  expect(get).toHaveBeenCalledTimes(1);
});

it.each(["unchanged", "baseline", "unavailable"] as const)("does not flag %s runs as changes", state => {
  render(<MonitorHistoryEntry item={{ ...item, change_summary: { state, added: 0, modified: 0, removed: 0 } }} />);
  expect(screen.queryByRole("button", { name: /change/ })).not.toBeInTheDocument();
  expect(screen.getByText(state === "unchanged" ? "No changes" : state === "baseline" ? "Baseline" : "Comparison unavailable")).toBeInTheDocument();
});

it("retries a failed comparison without reporting it as unchanged", async () => {
  vi.spyOn(executionsService, "getComparison").mockRejectedValueOnce(new Error("Temporary failure")).mockResolvedValueOnce(comparison);
  render(<MonitorHistoryEntry item={item} />);
  fireEvent.click(screen.getByRole("button", { name: "1 change" }));
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button", { name: "Retry changes" }));
  await screen.findByText("DEMO");
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
