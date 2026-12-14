import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AgentExecutionCanvas } from "@/components/canvas/agent-execution-canvas";
import {
  computeDirectedPositions,
  pickDirectedEdgeSpec,
  pickShortestHandles,
} from "@/components/canvas/canvas-layouts";
import { ExecutionDetailView } from "@/components/executions/execution-detail-view";
import { WorkflowDetailView } from "@/components/workflows/workflow-detail-view";
import { executionsService } from "@/services/executions-service";
import { runEventsClient } from "@/services/run-events-client";
import { workflowsService } from "@/services/workflows-service";
import {
  EXECUTION_PIPELINE_NODES,
  GENERATION_PIPELINE_NODES,
  type ExecutionEvent,
} from "@/types/events";
import type { ExecutionRecord } from "@/types/execution";
import type { WorkflowRecord } from "@/types/workflow";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  usePathname: () => "/workflows/wf_test_01",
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

const SAMPLE_WORKFLOW: WorkflowRecord = {
  id: "wf_test_01",
  name: "Product Search Workflow",
  description: "Search demo catalog and extract matching cards.",
  version: 1,
  status: "draft",
  source_recording_id: "rec_demo_01",
  generation_run_id: "gen_demo_01",
  proposed_actions_count: 1,
  created_at: "2026-12-10T10:00:00Z",
  updated_at: "2026-12-10T10:00:00Z",
  validation_result: {
    valid: true,
    errors: [],
    warnings: [],
    workflow_id: "wf_test_01",
    step_count: 3,
    input_count: 1,
  },
  definition: {
    schema_version: "1.0.0",
    id: "wf_test_01",
    version: 1,
    name: "Product Search Workflow",
    description: "Search demo catalog and extract matching cards.",
    status: "draft",
    source_recording_id: "rec_demo_01",
    entry_step: "step_001",
    inputs: [
      {
        id: "product",
        name: "Product Query",
        type: "string",
        required: true,
        default: "Laptop",
        detection_reason: "Entered into searchbox",
      },
    ],
    outputs: [
      {
        id: "products",
        name: "Matching Products",
        type: "array",
        source_step_id: "step_003",
        approved: false,
      },
    ],
    permissions: {
      allowed_domains: ["localhost"],
      allowed_origins: ["http://localhost:8080"],
      allow_external_navigation: false,
      require_consequential_action_approval: true,
      allow_data_extraction: true,
      approved_extraction_selectors: [".product-card"],
    },
    settings: {
      browser: "chromium",
      execution_mode: "headed",
      timeout_ms: 10000,
      max_retries: 2,
      self_healing: false,
    },
    trigger_preferences: { mode: "manual", scheduling_enabled: false },
    reporting: { enabled: false, trigger: "never", format: "brief" },
    monitoring: {
      enabled: false,
      comparison_strategy: "previous_successful_execution",
      snapshot_retention_limit: 25,
    },
    steps: [
      {
        id: "step_001",
        type: "navigate",
        name: "Open Catalog",
        intent: "Navigate to demo catalog",
        parameters: { url: "http://localhost:8080/" },
        expected_outcomes: [],
        requires_approval: false,
        repeatable: true,
        source_event_ids: ["evt_1"],
        next_step: "step_002",
      },
      {
        id: "step_002",
        type: "fill",
        name: "Enter Query",
        intent: "Fill search field",
        parameters: { value: "{{inputs.product}}" },
        expected_outcomes: [],
        requires_approval: false,
        repeatable: true,
        source_event_ids: ["evt_2"],
        next_step: "step_003",
      },
      {
        id: "step_003",
        type: "extract",
        name: "Collect Product Details",
        intent: "Collect visible product cards after filtering",
        parameters: { output_key: "products", collection_selector: ".product-card" },
        expected_outcomes: [],
        requires_approval: false,
        repeatable: true,
        source_event_ids: [],
        next_step: null,
      },
    ],
  },
};

const SAMPLE_EXECUTION: ExecutionRecord = {
  execution_id: "exec_test_01",
  run_id: "exec_test_01",
  workflow_id: "wf_test_01",
  workflow_name: "Product Search Workflow",
  workflow_version: 2,
  trigger_type: "manual",
  sanitized_inputs: { product: "Headphones" },
  execution_mode: "headed",
  status: "completed",
  validation_status: "outcome_validated",
  started_at: "2026-12-10T10:05:00Z",
  completed_at: "2026-12-10T10:05:02Z",
  duration_ms: 1420,
  completed_step_count: 2,
  total_steps: 2,
  sources_checked: ["http://localhost:8080/"],
  snapshot_id: "snap_01",
  step_results: [
    {
      step_id: "step_001",
      step_name: "Open Catalog",
      action_type: "navigate",
      status: "succeeded",
      validation_status: "action_completed",
      validation_outcomes: [],
      started_at: "2026-12-10T10:05:00Z",
      duration_ms: 400,
      attempts: 1,
      selector_used: "url=http://localhost:8080/",
    },
  ],
  extracted_outputs: [
    {
      output_id: "products",
      name: "Products",
      output_type: "array",
      source_url: "http://localhost:8080/",
      source_step_id: "step_003",
      extracted_at: "2026-12-10T10:05:02Z",
      value: [{ name: "Studio Headphones", price: "$199" }],
      valid: true,
    },
  ],
  summary: {
    workflow_id: "wf_test_01",
    workflow_name: "Product Search Workflow",
    execution_id: "exec_test_01",
    status: "completed",
    trigger_type: "manual",
    started_at: "2026-12-10T10:05:00Z",
    duration_ms: 1420,
    total_steps: 2,
    completed_steps: 2,
    failed_steps: 0,
    results_validated: true,
    validation_status: "outcome_validated",
    extracted_output_counts: { products: 1 },
    sources_checked: ["http://localhost:8080/"],
    errors: [],
    incomplete_work: [],
    summary_text: "Workflow completed 2/2 steps in 1420 ms (products: 1).",
  },
};

describe("Phase 2.5 Obsidian Studio Canvas, Review, and Execution", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("supports Simplified, Detailed Trace, and accessible List modes without Phase 3 standby nodes", () => {
    const events: ExecutionEvent[] = [
      {
        id: "re_1",
        run_id: "gen_01",
        sequence_number: 1,
        event_type: "agent.completed",
        timestamp: "2026-12-10T10:00:01Z",
        node_id: "interpreter_agent",
        status: "completed",
        message: "Interpreter extracted 1 variable",
        duration_ms: 520,
        metadata: {
          model: "gemini-2.5-flash",
          provider: "gemini",
          input_tokens: 410,
          output_tokens: 220,
          estimated_cost_usd: 0.00019,
        },
      },
    ];

    render(
      <AgentExecutionCanvas
        title="Automation Build Pipeline"
        pipelineMode="generation"
        nodeSpecs={GENERATION_PIPELINE_NODES}
        events={events}
      />
    );

    // Simplified is the default view
    expect(screen.getByTestId("canvas-node-stage_understand")).toBeInTheDocument();
    expect(screen.queryByTestId("node-inspector-panel")).not.toBeInTheDocument();
    expect(screen.queryByText(/Phase 3 Standby/i)).not.toBeInTheDocument();

    // Switch to Detailed Trace to inspect individual stages
    fireEvent.click(screen.getByTestId("canvas-mode-detailed"));
    expect(screen.getByTestId("canvas-node-interpreter_agent")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("canvas-node-interpreter_agent"));
    expect(screen.getByTestId("node-inspector-panel")).toBeInTheDocument();
    expect(screen.getByText(/Interpreter extracted 1 variable/i)).toBeInTheDocument();
    expect(screen.getAllByText(/gemini-2.5-flash/i).length).toBeGreaterThan(0);

    fireEvent.click(screen.getByTestId("close-inspector-btn"));
    expect(screen.queryByTestId("node-inspector-panel")).not.toBeInTheDocument();

    // Accessible list alternative
    fireEvent.click(screen.getByTestId("canvas-mode-list"));
    expect(screen.getByTestId("canvas-list-view")).toBeInTheDocument();
  });

  it("omits standby nodes in execution pipeline", () => {
    expect(EXECUTION_PIPELINE_NODES.some((n) => n.id === "recovery_standby")).toBe(false);
    expect(EXECUTION_PIPELINE_NODES.some((n) => n.id === "reporter_standby")).toBe(false);
  });

  it("renders Review-first workflow details, single Approve CTA, and transitions to Run configuration", async () => {
    const approvedWf: WorkflowRecord = {
      ...SAMPLE_WORKFLOW,
      status: "approved",
      approved_version: 1,
      approval_hash: "abc123",
    };
    vi.spyOn(workflowsService, "getById").mockResolvedValue(SAMPLE_WORKFLOW);
    const approveSpy = vi
      .spyOn(workflowsService, "approve")
      .mockResolvedValue(approvedWf);

    render(<WorkflowDetailView workflowId="wf_test_01" />);

    await waitFor(() => {
      expect(screen.getByText("Product Search Workflow")).toBeInTheDocument();
    });

    expect(screen.getByTestId("studio-stage-indicator")).toBeInTheDocument();
    // Inputs and browser actions are immediately visible without opening collapsed accordions
    expect(screen.getByText("Product Query")).toBeInTheDocument();
    expect(screen.getByText("Open Catalog")).toBeInTheDocument();
    expect(screen.getByText("Enter Query")).toBeInTheDocument();
    // Proposed additions are itemized clearly
    expect(screen.getByTestId("proposed-additions-section")).toHaveTextContent(
      "Collect Product Details"
    );
    // Consolidated single approval button
    expect(screen.getAllByTestId("approve-workflow-btn")).toHaveLength(1);

    fireEvent.click(screen.getByTestId("approve-workflow-btn"));
    await waitFor(() => {
      expect(approveSpy).toHaveBeenCalledWith("wf_test_01");
      expect(screen.getByTestId("run-workflow-btn")).toBeDisabled();
    });

    expect(screen.getByText("Watch browser")).toBeInTheDocument();
    expect(screen.getByText("Run in background")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("confirm-execution-checkbox"));
    expect(screen.getByTestId("run-workflow-btn")).not.toBeDisabled();
  });

  it("computes consistent left-to-right positions and directional edge anchors", () => {
    const positions = computeDirectedPositions(GENERATION_PIPELINE_NODES);
    // Row 1 strictly L->R, Row 2 strictly L->R
    expect(positions.recording_input.x).toBeLessThan(positions.interpreter_agent.x);
    expect(positions.schema_validation.x).toBeLessThan(positions.user_approval.x);

    expect(pickDirectedEdgeSpec({ x: 0, y: 84 }, { x: 284, y: 84 })).toEqual({
      sourceHandle: "src-right",
      targetHandle: "tgt-left",
      edgeType: "default",
    });
    expect(pickDirectedEdgeSpec({ x: 852, y: 36 }, { x: 142, y: 212 })).toEqual({
      sourceHandle: "src-bottom",
      targetHandle: "tgt-top",
      edgeType: "smoothstep",
    });

    expect(pickShortestHandles({ x: 0, y: 0 }, { x: 290, y: 0 })).toEqual({
      sourceHandle: "src-right",
      targetHandle: "tgt-left",
    });
  });

  it("preserves ExecutionDetailView summary, outputs, and renders Studio Results + Agent Activity canvas", async () => {
    vi.spyOn(executionsService, "getById").mockResolvedValue(SAMPLE_EXECUTION);
    vi.spyOn(executionsService, "getRecoveryAttempts").mockResolvedValue([]);
    vi.spyOn(executionsService, "getPendingRecovery").mockResolvedValue(null);
    vi.spyOn(executionsService, "getComparison").mockResolvedValue({
      compatible: false,
      reason: "First execution baseline saved.",
      current_execution_id: "exec_test_01",
      added: [],
      removed: [],
      modified: [],
      unchanged_count: 0,
      summary_text: "First completed run — saved as baseline.",
    });
    vi.spyOn(executionsService, "getReport").mockResolvedValue({
      id: "rpt_test_01",
      execution_id: "exec_test_01",
      workflow_id: "wf_test_01",
      workflow_version: 2,
      schema_version: "1.0.0",
      status: "completed",
      generation_mode: "deterministic",
      title: "Product Search Workflow — Execution Report",
      executive_summary: "Workflow completed 2/2 steps in 1420 ms (products: 1).",
      execution_status: "completed",
      key_findings: [],
      accomplishments: ["Completed Open Catalog"],
      detected_changes: [],
      warnings: [],
      incomplete_work: [],
      source_references: ["http://localhost:8080/"],
      recommended_next_steps: [],
      estimated_cost_usd: 0,
      duration_ms: 25,
      generated_at: "2026-12-10T10:05:02Z",
    });
    vi.spyOn(runEventsClient, "getHistory").mockResolvedValue([]);

    render(<ExecutionDetailView executionId="exec_test_01" />);

    await waitFor(() => {
      expect(
        screen.getByText(/Workflow completed 2\/2 steps in 1420 ms/i)
      ).toBeInTheDocument();
    });
    expect(screen.getByTestId("studio-stage-indicator")).toBeInTheDocument();
    expect(screen.getByTestId("result-card-products")).toBeInTheDocument();

    const canvasTab = screen.getByRole("tab", { name: /Agent Activity/i });
    fireEvent.mouseDown(canvasTab, { button: 0, ctrlKey: false });
    fireEvent.click(canvasTab);
    expect(await screen.findByTestId("agent-execution-canvas")).toBeInTheDocument();
  });
});
