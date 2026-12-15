import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { CompilerFeedback, WorkflowEditor, ExtractionPreview } from "@/components/workflows/workflow-editor";
import { workflowsService } from "@/services/workflows-service";
import type { WorkflowRecord } from "@/types/workflow";

afterEach(() => vi.restoreAllMocks());
const workflow = { id: "wf", name: "Announcement monitor", description: "Read records", version: 1, status: "approved",
  definition: { id: "wf", name: "Announcement monitor", description: "Read records", entry_step: "nav", inputs: [], outputs: [],
    steps: [{ id: "nav", type: "navigate", name: "Open feed", intent: "Open", parameters: { url: "http://localhost:8080/announcements.html" }, expected_outcomes: [], source_event_ids: [], requires_approval: false, repeatable: true, next_step: "extract" },
      { id: "extract", type: "extract", name: "Collect records", intent: "Read visible titles", parameters: { output_key: "records", collection_selector: ".record", fields: { title: ".title" } }, expected_outcomes: [], source_event_ids: [], requires_approval: false, repeatable: true }] },
  validation_result: { valid: true, errors: [], warnings: [] } } as unknown as WorkflowRecord;

it("reorders and saves a new review draft with a consistent linear chain", async () => {
  const validate = vi.spyOn(workflowsService, "validate").mockResolvedValue({ valid: false, errors: ["Navigate before extracting"], warnings: [], step_count: 2, input_count: 0 });
  const update = vi.spyOn(workflowsService, "update").mockResolvedValue({ ...workflow, status: "draft", approval_hash: null });
  const saved = vi.fn();
  render(<WorkflowEditor workflow={workflow} onSaved={saved} />);
  fireEvent.click(screen.getByRole("button", { name: "Edit automation" }));
  fireEvent.click(screen.getByRole("button", { name: "Move Collect records up" }));
  fireEvent.click(screen.getByRole("button", { name: "Validate changes" }));
  await screen.findByRole("alert");
  expect(screen.getByRole("alert")).toHaveTextContent("Navigate before extracting");
  fireEvent.click(screen.getByRole("button", { name: "Save for review" }));
  await waitFor(() => expect(saved).toHaveBeenCalledOnce());
  const patch = update.mock.calls[0][1];
  expect(patch.steps?.[0].id).toBe("extract"); expect(patch.steps?.[0].next_step).toBe("nav"); expect(patch.steps?.[1].next_step).toBeNull();
  expect(validate).toHaveBeenCalledTimes(2);
});

it("shows field structure without fabricating sample values", () => {
  render(<ExtractionPreview step={workflow.definition.steps[1]} />);
  expect(screen.getByText("title")).toBeInTheDocument();
  expect(screen.getByText("Proposed · unverified")).toBeInTheDocument();
  expect(screen.getByText(/verified during an authorized run/)).toBeInTheDocument();
});

it("makes blocking compiler errors visible and notes progressively disclosed", () => {
  render(<CompilerFeedback result={{ valid: false, errors: ["A required dependency runs later"], warnings: ["No live extraction test"], step_count: 2, input_count: 0 }} />);
  expect(screen.getByRole("alert")).toHaveTextContent("A required dependency runs later");
  expect(screen.getByText("Review notes (1)")).toBeInTheDocument();
});
