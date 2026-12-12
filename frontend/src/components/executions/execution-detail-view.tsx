"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Globe,
  RotateCcw,
  Square,
  XCircle,
} from "lucide-react";
import { AgentExecutionCanvas } from "@/components/canvas/agent-execution-canvas";
import { JsonPreview } from "@/components/recordings/json-preview";
import { ErrorState } from "@/components/shared/error-state";
import { StudioStageIndicator } from "@/components/studio/studio-stage-indicator";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { executionsService } from "@/services/executions-service";
import { runEventsClient } from "@/services/run-events-client";
import { EXECUTION_PIPELINE_NODES, type ExecutionEvent } from "@/types/events";
import type { ExecutionRecord } from "@/types/execution";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

export function ExecutionDetailView({ executionId }: { executionId: string }) {
  const [execution, setExecution] = useState<ExecutionRecord | null>(null);
  const [events, setEvents] = useState<ExecutionEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [detailsOpen, setDetailsOpen] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rec = await executionsService.getById(executionId);
      setExecution(rec);
      const hist = await runEventsClient.getHistory(rec.run_id);
      setEvents(hist);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load execution.");
    } finally {
      setLoading(false);
    }
  }, [executionId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (!execution) return;
    if (execution.status !== "running" && execution.status !== "queued") {
      return;
    }
    const unsub = runEventsClient.subscribe(
      execution.run_id,
      (evt) => {
        setEvents((prev) =>
          prev.some((e) => e.id === evt.id) ? prev : [...prev, evt]
        );
      },
      () => {
        void executionsService.getById(execution.execution_id).then(setExecution);
      }
    );
    return () => unsub();
  }, [execution?.execution_id, execution?.run_id, execution?.status]);

  async function handleCancel() {
    if (!execution) return;
    const updated = await executionsService.cancel(execution.execution_id);
    setExecution(updated);
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-80 w-full" />
      </div>
    );
  }

  if (error || !execution) {
    return (
      <ErrorState
        title="Unable to load execution"
        message={error || "Execution not found."}
        onRetry={() => void loadData()}
      />
    );
  }

  const isRunning = execution.status === "running" || execution.status === "queued";
  const isSucceeded = execution.status === "completed" || execution.status === "succeeded";

  return (
    <div className="space-y-5">
      <div>
        <Link
          href="/executions"
          className="inline-flex items-center gap-1.5 text-[13px] font-medium text-ink-secondary hover:text-ink-primary"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to Executions</span>
        </Link>
      </div>

      <StudioStageIndicator
        activeStage="run"
        completedStages={
          isSucceeded ? ["record", "build", "review", "run"] : ["record", "build", "review"]
        }
        workflowHref={`/workflows/${encodeURIComponent(execution.workflow_id)}`}
        statusLabel={
          isRunning
            ? "Running in Chromium..."
            : isSucceeded
              ? "Execution completed"
              : `Status: ${execution.status}`
        }
      />

      <header className="space-y-4 border-b border-border pb-5">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.02em] text-ink-primary">
                {execution.workflow_name}
              </h1>
              <Badge
                variant={
                  isSucceeded
                    ? "success"
                    : execution.status === "failed"
                      ? "destructive"
                      : "warning"
                }
              >
                {execution.status}
              </Badge>
            </div>
            <p className="mt-1 text-[13px] text-ink-secondary">
              {execution.execution_mode === "headed" ? "Watch browser" : "Run in background"} ·{" "}
              <span className="tabular-nums">
                {execution.completed_step_count}/{execution.total_steps} steps
              </span>{" "}
              · <span className="tabular-nums">{formatDurationMs(execution.duration_ms)}</span>
              <button
                type="button"
                onClick={() => setDetailsOpen((prev) => !prev)}
                className="ml-3 inline-flex items-center gap-1 rounded-button px-1.5 py-0.5 text-[12px] text-ink-muted hover:bg-hover hover:text-ink-primary"
              >
                {detailsOpen ? (
                  <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>Technical metadata</span>
              </button>
            </p>
          </div>

          <div className="flex items-center gap-2">
            {isRunning ? (
              <Button variant="outline" size="sm" onClick={() => void handleCancel()}>
                <Square className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Cancel Execution</span>
              </Button>
            ) : (
              <Button size="sm" asChild>
                <Link href={`/workflows/${encodeURIComponent(execution.workflow_id)}`}>
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Run Again</span>
                </Link>
              </Button>
            )}
            <Button variant="outline" size="sm" asChild>
              <Link href={`/workflows/${encodeURIComponent(execution.workflow_id)}`}>
                Review Automation
              </Link>
            </Button>
          </div>
        </div>

        {detailsOpen ? (
          <div className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface text-[12px] sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-5">
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Execution ID</span>
              <span className="font-mono text-ink-primary">{execution.execution_id}</span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Trigger / Mode</span>
              <span className="font-mono text-ink-primary">
                {execution.trigger_type} · {execution.execution_mode}
              </span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Validation</span>
              <span className="font-mono text-ink-primary">{execution.validation_status}</span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Duration</span>
              <span className="font-mono tabular-nums text-ink-primary">
                {formatDurationMs(execution.duration_ms)}
              </span>
            </div>
            <div className="px-4 py-2.5">
              <span className="block text-[11px] text-ink-muted">Snapshot</span>
              <span className="font-mono text-ink-primary">
                {execution.snapshot_id || "None"}
              </span>
            </div>
          </div>
        ) : null}
      </header>

      {execution.summary ? (
        <section
          aria-label="Deterministic execution summary"
          className="rounded-panel border border-border bg-surface p-4 text-[13px]"
        >
          <p className="font-semibold text-ink-primary">Deterministic Execution Summary</p>
          <p className="mt-1 text-ink-secondary">{execution.summary.summary_text}</p>
          {execution.sources_checked.length > 0 ? (
            <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-ink-muted">
              <Globe className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="font-mono">{execution.sources_checked.join(", ")}</span>
            </div>
          ) : null}
        </section>
      ) : null}

      <Tabs defaultValue="canvas">
        <TabsList>
          <TabsTrigger value="canvas">Execution Canvas &amp; Timeline</TabsTrigger>
          <TabsTrigger value="steps">
            Step Results ({execution.step_results.length})
          </TabsTrigger>
          <TabsTrigger value="outputs">
            Outputs ({execution.extracted_outputs.length})
          </TabsTrigger>
          <TabsTrigger value="json">Structured JSON</TabsTrigger>
        </TabsList>

        <TabsContent value="canvas">
          <AgentExecutionCanvas
            title="Playwright Execution Pipeline"
            pipelineMode="execution"
            nodeSpecs={EXECUTION_PIPELINE_NODES}
            events={events}
            defaultViewMode="simplified"
          />
        </TabsContent>

        <TabsContent value="steps">
          <div className="divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface">
            {execution.step_results.map((sr) => (
              <div key={sr.step_id} className="space-y-1 px-4 py-3 text-[13px]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {sr.status === "succeeded" ? (
                      <CheckCircle2 className="h-4 w-4 text-status-success" aria-hidden="true" />
                    ) : (
                      <XCircle className="h-4 w-4 text-status-error" aria-hidden="true" />
                    )}
                    <span className="font-medium text-ink-primary">
                      {sr.step_name || sr.step_id}
                    </span>
                    {sr.action_type ? (
                      <Badge variant="secondary">{sr.action_type}</Badge>
                    ) : null}
                  </div>
                  <span className="font-mono text-[12px] tabular-nums text-ink-muted">
                    {formatDurationMs(sr.duration_ms)} · attempts: {sr.attempts}
                  </span>
                </div>
                {sr.selector_used ? (
                  <p className="font-mono text-[11px] text-ink-muted">
                    selector: {sr.selector_used}
                  </p>
                ) : null}
                {sr.error_message ? (
                  <p className="text-[12px] text-status-error">{sr.error_message}</p>
                ) : null}
              </div>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="outputs" className="space-y-3">
          {execution.extracted_outputs.length === 0 ? (
            <div className="rounded-panel border border-border bg-surface p-4 text-[13px] text-ink-secondary">
              No extracted outputs were produced during this execution.
            </div>
          ) : (
            execution.extracted_outputs.map((out) => (
              <div
                key={out.output_id}
                className="rounded-panel border border-border bg-surface p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-[12px]">
                  <span className="font-semibold text-ink-primary">
                    {out.name} ({out.output_id})
                  </span>
                  <span className="font-mono text-[11px] text-ink-muted">
                    {out.source_url} · {formatTimestamp(out.extracted_at)}
                  </span>
                </div>
                <pre className="mt-2 max-h-80 overflow-auto rounded border border-border bg-app p-3 font-mono text-[11px] text-ink-secondary">
                  {JSON.stringify(out.value, null, 2)}
                </pre>
              </div>
            ))
          )}
        </TabsContent>

        <TabsContent value="json">
          <JsonPreview data={execution} filename={`${execution.execution_id}.json`} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
