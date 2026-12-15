import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AgentExecutionCanvas } from "@/components/canvas/agent-execution-canvas";
import { RecoveryProgress } from "@/components/recovery/recovery-progress";
import { RecoveryReviewDialog } from "@/components/recovery/recovery-review-dialog";
import { RecoverySummaryPanel } from "@/components/recovery/recovery-summary";
import { ReportView } from "@/components/reports/report-view";
import { ComparisonResultPanel } from "@/components/results/comparison-result";
import { ResultRenderer } from "@/components/results/result-renderer";
import { EXECUTION_PIPELINE_NODES, type ExecutionEvent } from "@/types/events";
import type { ExtractedOutput } from "@/types/execution";
import type {
  ExecutionReport,
  PendingRecoveryApproval,
  RecoveryAttemptRecord,
  SnapshotComparisonResult,
} from "@/types/phase3";

describe("Phase 3 Results, Reporter, Comparison, and Recovery UI", () => {
  it("renders adaptive schema-driven results for announcements and generic tables with CSV export", () => {
    const annOutput: ExtractedOutput = {
      output_id: "announcements",
      name: "Model Announcements",
      output_type: "array",
      source_url: "http://localhost:8080/announcements.html",
      source_step_id: "step_003",
      extracted_at: "2026-12-12T10:00:00Z",
      valid: true,
      value: [
        {
          id: "ann-004",
          title: "Semantic Recovery Contract",
          published_at: "2026-12-10",
          status: "Preview",
          summary: "Added UI drift self-healing.",
        },
      ],
    };

    const productOutput: ExtractedOutput = {
      output_id: "products",
      name: "Matching Products",
      output_type: "array",
      source_url: "http://localhost:8080/",
      source_step_id: "step_004",
      extracted_at: "2026-12-12T10:00:00Z",
      valid: true,
      value: [{ name: "Echo Dock Pro", price: "$149", stock: true }],
    };

    render(
      <div>
        <ResultRenderer output={annOutput} />
        <ResultRenderer output={productOutput} />
      </div>
    );

    expect(screen.getByText("Semantic Recovery Contract")).toBeInTheDocument();
    expect(screen.getByText("Echo Dock Pro")).toBeInTheDocument();
    expect(screen.getByTestId("export-csv-products")).toBeInTheDocument();
  });

  it("renders historical comparison diffs and incompatible baseline state", () => {
    const diff: SnapshotComparisonResult = {
      compatible: true,
      baseline_execution_id: "exec_prev",
      current_execution_id: "exec_curr",
      added: [
        {
          record_key: "Echo Dock Pro",
          change_type: "added",
          current_record: { name: "Echo Dock Pro", price: "$149" },
          field_diffs: [],
        },
      ],
      removed: [],
      modified: [
        {
          record_key: "AeroBook Pro",
          change_type: "modified",
          field_diffs: [
            {
              field: "price",
              previous_value: "$1,200",
              current_value: "$1,175",
              numeric_delta: -25,
              percent_change: -2.08,
            },
          ],
        },
      ],
      unchanged_count: 1,
      summary_text: "Compared with exec_prev: 1 added, 1 modified, 0 removed.",
    };

    render(<ComparisonResultPanel comparison={diff} />);
    expect(screen.getByText("Echo Dock Pro")).toBeInTheDocument();
    expect(screen.getByText(/AeroBook Pro/)).toBeInTheDocument();
    expect(screen.getByText(/\(-25, -2.08%\)/)).toBeInTheDocument();

    const noChanges: SnapshotComparisonResult = {
      compatible: true,
      baseline_execution_id: "exec_prev",
      current_execution_id: "exec_curr_2",
      added: [],
      removed: [],
      modified: [],
      unchanged_count: 3,
      summary_text: "No changes detected compared to baseline.",
    };
    render(<ComparisonResultPanel comparison={noChanges} />);
    expect(screen.getByText("No changes since previous run")).toBeInTheDocument();
    expect(screen.getByText("Everything matches your previous run")).toBeInTheDocument();
  });

  it("renders Reporter Agent report, filters unsafe URLs, and supports Generate AI Report", () => {
    const onGenerate = vi.fn();
    const report: ExecutionReport = {
      id: "rpt_1",
      execution_id: "exec_1",
      workflow_id: "wf_1",
      workflow_version: 1,
      schema_version: "1.0.0",
      status: "completed",
      generation_mode: "deterministic",
      title: "Catalog Search Report",
      executive_summary: "Found 1 matching product and 1 price change.",
      execution_status: "completed",
      key_findings: [
        {
          id: "f1",
          title: "Price drop observed",
          description: "AeroBook Pro dropped by $25.",
          category: "change",
          supporting_output_ids: ["products"],
          source_urls: ["http://localhost:8080/", "javascript:alert(1)"],
        },
      ],
      accomplishments: ["Completed Click Search (recovered via Tier 2)"],
      detected_changes: ["Modified AeroBook Pro"],
      warnings: [],
      incomplete_work: [],
      source_references: ["http://localhost:8080/", "javascript:alert(1)"],
      recommended_next_steps: [],
      estimated_cost_usd: 0,
      duration_ms: 120,
      generated_at: "2026-12-12T10:00:00Z",
    };

    render(
      <ReportView
        report={report}
        loading={false}
        generating={false}
        error={null}
        onGenerateAiReport={onGenerate}
      />
    );

    expect(screen.getByText("Catalog Search Report")).toBeInTheDocument();
    expect(screen.getByText("Price drop observed")).toBeInTheDocument();
    // Unsafe javascript: links must never render
    expect(screen.queryByText(/javascript:alert/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId("generate-ai-report-btn"));
    expect(onGenerate).toHaveBeenCalledWith(true);
  });

  it("renders RecoveryReviewDialog, RecoveryProgress, RecoverySummary, and conditional Recovery Branch on canvas", () => {
    const decisionSpy = vi.fn();
    const pending: PendingRecoveryApproval = {
      approval_id: "apr_1",
      execution_id: "exec_1",
      workflow_id: "wf_1",
      step_id: "step_003",
      step_name: "Click Search",
      original_intent: "Submit search query",
      failure_reason: "Original button #search-submit-btn missing",
      proposed_locator: "css=#run-catalog-filter",
      candidate_label: "Find Items",
      explanation: "Matched Find Items button near catalog search field.",
      uncertainty: "Button text changed from Search to Find Items.",
      allowed_origins: ["http://localhost:8080"],
      created_at: "2026-12-12T10:00:00Z",
      status: "pending",
    };

    const recEvents: ExecutionEvent[] = [
      {
        id: "e_1",
        run_id: "exec_1",
        sequence_number: 1,
        event_type: "recovery.started",
        timestamp: "2026-12-12T10:00:01Z",
        node_id: "recovery_manager",
        status: "running",
        message: "Recovering step Click Search",
        metadata: {},
      },
      {
        id: "e_2",
        run_id: "exec_1",
        sequence_number: 2,
        event_type: "recovery.succeeded",
        timestamp: "2026-12-12T10:00:02Z",
        node_id: "tier2_semantic",
        status: "succeeded",
        message: "Tier 2 matched Find Items",
        metadata: {},
      },
    ];

    const attempts: RecoveryAttemptRecord[] = [
      {
        id: "att_1",
        execution_id: "exec_1",
        workflow_id: "wf_1",
        workflow_version: 1,
        step_id: "step_003",
        step_name: "Click Search",
        failure_class: "element_not_found",
        tier: "tier2_semantic",
        status: "succeeded",
        original_selector: "css=#search-submit-btn",
        proposed_locator: "css=#run-catalog-filter",
        explanation: "Semantic match Find Items (score 0.84).",
        score: 0.84,
        requires_approval: false,
        validation_passed: true,
        duration_ms: 35,
        created_at: "2026-12-12T10:00:02Z",
      },
    ];

    render(
      <div>
        <RecoveryProgress events={recEvents} />
        <RecoverySummaryPanel attempts={attempts} />
        <RecoveryReviewDialog
          pending={pending}
          submitting={false}
          onDecision={decisionSpy}
        />
        <AgentExecutionCanvas
          title="Execution & Recovery"
          pipelineMode="execution"
          nodeSpecs={EXECUTION_PIPELINE_NODES}
          events={recEvents}
        />
      </div>
    );

    expect(screen.getByTestId("recovery-progress-banner")).toBeInTheDocument();
    expect(screen.getByTestId("recovery-summary-panel")).toHaveTextContent(
      "Semantic match Find Items"
    );
    expect(screen.getByTestId("canvas-node-stage_rec_detect")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("recovery-approve-btn"));
    expect(decisionSpy).toHaveBeenCalledWith("approve");
  });

  it("renders single-field text output cleanly as prose without raw key column", () => {
    const textOutput: ExtractedOutput = {
      output_id: "summary_note",
      name: "Extracted Product Description",
      output_type: "text",
      source_url: "http://localhost:8080/catalog",
      source_step_id: "step_005",
      extracted_at: "2026-12-12T10:00:00Z",
      valid: true,
      value: { text: "AeroBook Pro 14 includes 16GB unified memory." },
    };

    render(<ResultRenderer output={textOutput} />);
    expect(screen.getByTestId("result-text-summary_note")).toHaveTextContent(
      "AeroBook Pro 14 includes 16GB unified memory."
    );
    expect(screen.queryByRole("columnheader", { name: /^text$/i })).not.toBeInTheDocument();
  });

  it("clears all Running states on AgentExecutionCanvas once execution.completed arrives", () => {
    const terminalEvents: ExecutionEvent[] = [
      {
        id: "t_1",
        run_id: "exec_term",
        sequence_number: 1,
        event_type: "validation.completed",
        timestamp: "2026-12-14T10:00:01Z",
        node_id: "outcome_validation",
        status: "succeeded",
        message: "Validated outputs",
        metadata: {},
      },
      {
        id: "t_2",
        run_id: "exec_term",
        sequence_number: 2,
        event_type: "comparison.completed",
        timestamp: "2026-12-14T10:00:02Z",
        node_id: "snapshot_comparison",
        status: "succeeded",
        message: "Snapshot baseline saved",
        metadata: {},
      },
      {
        id: "t_3",
        run_id: "exec_term",
        sequence_number: 3,
        event_type: "report.started",
        timestamp: "2026-12-14T10:00:03Z",
        node_id: "reporter_agent",
        status: "running",
        message: "Generating report",
        metadata: {},
      },
      {
        id: "t_4",
        run_id: "exec_term",
        sequence_number: 4,
        event_type: "execution.completed",
        timestamp: "2026-12-14T10:00:04Z",
        node_id: "summary_report",
        status: "succeeded",
        message: "Run completed",
        metadata: {},
      },
    ];

    render(
      <AgentExecutionCanvas
        title="Execution Activity"
        pipelineMode="execution"
        nodeSpecs={EXECUTION_PIPELINE_NODES}
        events={terminalEvents}
      />
    );

    expect(screen.queryByText(/^Running$/i)).not.toBeInTheDocument();
    expect(screen.getByTestId("canvas-node-stage_verify")).toHaveTextContent("Completed");
    expect(screen.getByTestId("canvas-node-stage_report")).toHaveTextContent("Completed");
  });

  it("shows a helpful empty-capture fallback for empty object outputs and strips Execution Report suffix", () => {
    const emptyObjOutput: ExtractedOutput = {
      output_id: "product_details",
      name: "Product Details",
      output_type: "object",
      source_url: "http://localhost:8080/?q=Mouse",
      source_step_id: "step_004",
      extracted_at: "2026-12-14T13:55:21Z",
      valid: true,
      value: {},
    };

    const report: ExecutionReport = {
      id: "rpt_clean_title",
      execution_id: "exec_clean",
      workflow_id: "wf_1",
      workflow_version: 1,
      schema_version: "1.0.0",
      status: "completed",
      generation_mode: "ai",
      title: "Search And View Product Details Execution Report",
      executive_summary: "Completed all 6 steps.",
      execution_status: "completed",
      key_findings: [],
      accomplishments: [],
      detected_changes: [],
      warnings: [],
      incomplete_work: [],
      source_references: [],
      recommended_next_steps: [],
      estimated_cost_usd: 0,
      duration_ms: 800,
      generated_at: "2026-12-14T13:55:29Z",
    };

    render(
      <div>
        <ResultRenderer output={emptyObjOutput} />
        <ReportView
          report={report}
          loading={false}
          generating={false}
          error={null}
          onGenerateAiReport={vi.fn()}
        />
      </div>
    );

    expect(screen.getByTestId("result-empty-product_details")).toHaveTextContent(
      /No fields were captured on this step/i
    );
    expect(
      screen.getByRole("heading", { name: "Search And View Product Details" })
    ).toBeInTheDocument();
  });
});
