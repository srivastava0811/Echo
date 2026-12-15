"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Clock,
  Download,
  GitBranch,
  Globe,
  Loader2,
  ShieldCheck,
  Square,
} from "lucide-react";
import { AgentExecutionCanvas } from "@/components/canvas/agent-execution-canvas";
import { DeleteRecordingDialog } from "@/components/recordings/delete-recording-dialog";
import { EventInspector } from "@/components/recordings/event-inspector";
import { EventTimeline } from "@/components/recordings/event-timeline";
import { JsonPreview } from "@/components/recordings/json-preview";
import { ErrorState } from "@/components/shared/error-state";
import { StatusIndicator } from "@/components/shared/status-indicator";
import { StudioStageIndicator } from "@/components/studio/studio-stage-indicator";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { useRecordingDetail } from "@/hooks/use-recording-detail";
import { runEventsClient } from "@/services/run-events-client";
import { workflowsService } from "@/services/workflows-service";
import {
  GENERATION_PIPELINE_NODES,
  type ExecutionEvent,
  type GenerationRunRecord,
} from "@/types/events";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

function getFriendlyGenerationStatus(
  events: ExecutionEvent[],
  generating: boolean,
  run: GenerationRunRecord | null
): { title: string; detail: string } {
  if (run?.status === "completed") {
    if (events.some(e => e.node_id === "workflow_compiler" && e.status === "failed")) {
      return { title: "Draft saved; corrections required", detail: "Workflow validation found blocking issues. Review the draft's diagnostics before approval." };
    }
    return {
      title: "Automation ready for review",
      detail: "Echo synthesized reusable steps and configurable inputs from your demonstration.",
    };
  }
  if (run?.status === "cancelled") {
    return {
      title: "Workflow generation cancelled",
      detail: "You can restart generation anytime from this recording.",
    };
  }
  if (run?.status === "failed") {
    return {
      title: "Workflow generation stopped",
      detail: run.error_message || "An error occurred while synthesizing this workflow.",
    };
  }
  if (!generating && events.length === 0) {
    return {
      title: "Ready to build automation",
      detail: "Click Create Workflow to let Echo interpret your demonstration and generate steps.",
    };
  }
  const latest = events[events.length - 1];
  if (!latest) {
    return {
      title: "Preparing your demonstration...",
      detail: "Validating sanitized recording events before analysis.",
    };
  }
  switch (latest.node_id) {
    case "recording_input":
    case "recording_validation":
      return {
        title: "Preparing your demonstration...",
        detail: latest.message || "Checking authorized origin and event sequence.",
      };
    case "interpreter_agent":
    case "interpretation_validation":
      return {
        title: "Understanding your task & identifying reusable inputs...",
        detail: latest.message || "Extracting user intent and candidate parameters.",
      };
    case "workflow_builder_agent":
      return {
        title: "Building your automation...",
        detail: latest.message || "Synthesizing browser actions and expected outcomes.",
      };
    case "schema_validation":
    case "security_policy":
    case "persist_draft":
      return {
        title: "Checking workflow actions and safety rules...",
        detail: latest.message || "Validating domains, selectors, and schema rules.",
      };
    case "user_approval":
      return {
        title: "Preparing your workflow for review...",
        detail: latest.message || "Draft saved and awaiting your approval.",
      };
    default:
      return {
        title: "Building automation...",
        detail: latest.message || "Processing recorded interactions.",
      };
  }
}

export function RecordingDetailView({ recordingId }: { recordingId: string }) {
  const router = useRouter();
  const { notify } = useToast();
  const { recording, loading, error, deleting, refresh, remove } =
    useRecordingDetail(recordingId);
  const [selectedEventId, setSelectedEventId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<string>("inspector");
  const [generating, setGenerating] = useState(false);
  const [generationRun, setGenerationRun] = useState<GenerationRunRecord | null>(null);
  const [generationEvents, setGenerationEvents] = useState<ExecutionEvent[]>([]);
  const [generationError, setGenerationError] = useState<string | null>(null);
  const [elapsedMs, setElapsedMs] = useState(0);
  const unsubRef = useRef<(() => void) | null>(null);
  const autoBuildTriggeredRef = useRef(false);
  const compilerBlocked = generationEvents.some(e => e.node_id === "workflow_compiler" && e.status === "failed");

  useEffect(() => {
    return () => {
      unsubRef.current?.();
    };
  }, []);

  useEffect(() => {
    if (!generating) return;
    const started = Date.now();
    setElapsedMs(0);
    const interval = window.setInterval(() => {
      setElapsedMs(Date.now() - started);
    }, 250);
    return () => window.clearInterval(interval);
  }, [generating]);

  const handleGenerateWorkflow = useCallback(async () => {
    if (!recording || generating) return;
    setGenerationError(null);
    setGenerationEvents([]);
    setGenerationRun(null);
    setGenerating(true);
    setActiveTab("generation");

    try {
      const start = await workflowsService.startGeneration(recording.id);
      unsubRef.current?.();
      unsubRef.current = runEventsClient.subscribe(
        start.run_id,
        (evt) => {
          setGenerationEvents((prev) =>
            prev.some((existing) => existing.id === evt.id) ? prev : [...prev, evt]
          );
        },
        () => {
          void workflowsService
            .getGenerationRun(start.generation_id)
            .then((run) => {
              setGenerationRun(run);
              setGenerating(false);
              if (run.status === "completed") {
                notify({ title: "Automation draft saved. Review validation before approving.", tone: "info" });
              } else if (run.status === "failed") {
                setGenerationError(run.error_message || "Workflow generation failed.");
              }
            })
            .catch(() => {
              setGenerating(false);
            });
        }
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to start workflow generation.";
      setGenerationError(msg);
      setGenerating(false);
      notify({ title: msg, tone: "error" });
    }
  }, [generating, notify, recording]);

  useEffect(() => {
    if (!recording || autoBuildTriggeredRef.current) return;
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    if (params.get("action") === "build") {
      autoBuildTriggeredRef.current = true;
      void handleGenerateWorkflow();
    }
  }, [handleGenerateWorkflow, recording]);

  async function handleCancelGeneration() {
    if (!generationRun && unsubRef.current) {
      unsubRef.current();
    }
    const genId = generationEvents[0]?.run_id || generationRun?.id;
    if (!genId) return;
    try {
      const updated = await workflowsService.cancelGeneration(genId);
      setGenerationRun(updated);
      setGenerating(false);
      notify({ title: "Generation cancelled", tone: "info" });
    } catch {
      setGenerating(false);
    }
  }

  useEffect(() => {
    if (recording && recording.events.length > 0) {
      setSelectedEventId((prev) =>
        prev && recording.events.some((e) => e.id === prev)
          ? prev
          : recording.events[0].id
      );
    } else {
      setSelectedEventId(null);
    }
  }, [recording]);

  async function handleDelete() {
    const ok = await remove();
    if (ok) {
      notify({ title: "Recording deleted", tone: "success" });
      router.push("/recordings");
    }
  }

  function handleExportJson() {
    if (!recording) return;
    const blob = new Blob([JSON.stringify(recording, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${recording.id}.json`;
    link.click();
    URL.revokeObjectURL(url);
    notify({ title: `Exported ${recording.id}.json`, tone: "success" });
  }

  const selectedEvent =
    recording?.events.find((e) => e.id === selectedEventId) ??
    recording?.events[0] ??
    null;

  let hostLabel = recording?.authorized_origin ?? "";
  if (recording) {
    try {
      hostLabel = new URL(recording.authorized_origin).host;
    } catch {
      hostLabel = recording.authorized_origin;
    }
  }

  const progressCopy = getFriendlyGenerationStatus(
    generationEvents,
    generating,
    generationRun
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          href="/recordings"
          className="inline-flex items-center gap-1.5 text-[13px] font-medium text-ink-secondary transition-surface hover:text-ink-primary"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Back to Recordings</span>
        </Link>
      </div>

      {loading ? (
        <div className="space-y-4" data-testid="recording-detail-loading">
          <Skeleton className="h-24 w-full" />
          <div className="grid gap-6 lg:grid-cols-12">
            <Skeleton className="h-80 lg:col-span-7" />
            <Skeleton className="h-80 lg:col-span-5" />
          </div>
        </div>
      ) : error || !recording ? (
        <ErrorState
          title="Unable to load recording"
          message={error || "Recording not found."}
          onRetry={() => void refresh()}
        />
      ) : (
        <>
          <StudioStageIndicator
            activeStage={activeTab === "generation" ? "build" : "record"}
            completedStages={
              generationRun?.status === "completed"
                ? ["record", "build"]
                : activeTab === "generation"
                  ? ["record"]
                  : []
            }
            workflowHref={
              generationRun?.workflow_id
                ? `/workflows/${encodeURIComponent(generationRun.workflow_id)}`
                : null
            }
            statusLabel={
              generating
                ? "Building automation..."
                : generationRun?.status === "completed"
                  ? compilerBlocked ? "Draft needs corrections" : "Draft ready for review"
                  : `${recording.event_count} actions recorded`
            }
          />

          <header className="space-y-3 border-b border-border pb-5">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
              <div className="min-w-0 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1 className="text-[28px] font-semibold leading-9 tracking-[-0.02em] text-ink-primary">
                    {recording.name}
                  </h1>
                  <StatusIndicator status={recording.status} />
                </div>

                {recording.description ? (
                  <p className="max-w-2xl text-[14px] text-ink-secondary">
                    {recording.description}
                  </p>
                ) : null}

                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-0.5 text-[13px] text-ink-secondary">
                  <span className="inline-flex items-center gap-1.5">
                    <Globe className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
                    <span>{hostLabel}</span>
                  </span>
                  <span className="inline-flex items-center gap-1.5 tabular-nums">
                    <Clock className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
                    <span>{formatDurationMs(recording.duration_ms)}</span>
                  </span>
                  <span className="tabular-nums">
                    {recording.event_count}{" "}
                    {recording.event_count === 1 ? "action" : "actions"}
                  </span>
                  <span className="text-ink-muted tabular-nums">
                    Recorded {formatTimestamp(recording.created_at)}
                  </span>
                </div>
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                <Button
                  size="default"
                  onClick={() => void handleGenerateWorkflow()}
                  disabled={generating}
                  data-testid="generate-workflow-btn"
                >
                  {generating ? (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <GitBranch className="h-4 w-4" aria-hidden="true" />
                  )}
                  <span>{generating ? "Building Automation..." : "Create Workflow"}</span>
                </Button>
                <Button variant="outline" size="sm" onClick={handleExportJson}>
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Export JSON</span>
                </Button>
                <DeleteRecordingDialog
                  recordingName={recording.name}
                  deleting={deleting}
                  onConfirmDelete={handleDelete}
                />
              </div>
            </div>
          </header>

          <Tabs value={activeTab} onValueChange={setActiveTab}>
            <TabsList>
              <TabsTrigger value="inspector">
                Demonstration ({recording.events.length})
              </TabsTrigger>
              <TabsTrigger value="generation">Build Automation</TabsTrigger>
              <TabsTrigger value="json">Technical &amp; Structured JSON</TabsTrigger>
            </TabsList>

            <TabsContent value="inspector">
              <div className="grid items-start gap-6 lg:grid-cols-12">
                <div className="lg:col-span-7">
                  <EventTimeline
                    events={recording.events}
                    startedAt={recording.started_at}
                    selectedEventId={selectedEvent?.id ?? null}
                    onSelectEvent={setSelectedEventId}
                  />
                </div>
                <div className="lg:col-span-5">
                  <EventInspector event={selectedEvent} />
                </div>
              </div>
            </TabsContent>

            <TabsContent value="generation">
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-4 rounded-panel border border-border bg-surface px-5 py-4">
                  <div className="flex min-w-0 items-start gap-3">
                    {generating ? (
                      <Loader2
                        className="mt-0.5 h-5 w-5 shrink-0 animate-spin text-accent-text"
                        aria-hidden="true"
                      />
                    ) : generationRun?.status === "failed" ? (
                      <AlertCircle
                        className="mt-0.5 h-5 w-5 shrink-0 text-status-error"
                        aria-hidden="true"
                      />
                    ) : (
                      <GitBranch
                        className="mt-0.5 h-5 w-5 shrink-0 text-accent-text"
                        aria-hidden="true"
                      />
                    )}
                    <div className="min-w-0">
                      <p className="text-[15px] font-semibold text-ink-primary">
                        {progressCopy.title}
                      </p>
                      <p className="mt-0.5 text-[13px] text-ink-secondary">
                        {progressCopy.detail}
                      </p>
                    </div>
                  </div>

                  <div className="flex shrink-0 flex-wrap items-center gap-2">
                    {generating ? (
                      <>
                        <span className="font-mono text-[12px] tabular-nums text-ink-muted">
                          {formatDurationMs(elapsedMs)}
                        </span>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => void handleCancelGeneration()}
                        >
                          <Square className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Cancel</span>
                        </Button>
                      </>
                    ) : null}

                    {!generating &&
                    generationRun?.status !== "completed" &&
                    generationEvents.length === 0 &&
                    !generationError ? (
                      <Button size="sm" onClick={() => void handleGenerateWorkflow()}>
                        <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Create Workflow</span>
                      </Button>
                    ) : null}

                    {generationRun?.workflow_id ? (
                      <Button size="default" asChild data-testid="review-draft-workflow-btn">
                        <Link
                          href={`/workflows/${encodeURIComponent(generationRun.workflow_id)}`}
                        >
                          <span>Review Automation</span>
                          <ArrowRight className="h-4 w-4" aria-hidden="true" />
                        </Link>
                      </Button>
                    ) : null}
                  </div>
                </div>

                {generationError ? (
                  <ErrorState
                    title="Workflow generation error"
                    message={generationError}
                    onRetry={() => void handleGenerateWorkflow()}
                  />
                ) : null}

                <AgentExecutionCanvas
                  title="Automation Build Pipeline"
                  pipelineMode="generation"
                  nodeSpecs={GENERATION_PIPELINE_NODES}
                  events={generationEvents}
                  defaultViewMode="simplified"
                />

                {generationRun ? (
                  <details className="rounded-panel border border-border bg-surface px-4 py-3 text-[12px]">
                    <summary className="cursor-pointer font-medium text-ink-secondary hover:text-ink-primary">
                      Technical build summary ({formatDurationMs(generationRun.duration_ms)} ·{" "}
                      {generationRun.model_calls} model call
                      {generationRun.model_calls === 1 ? "" : "s"})
                    </summary>
                    <div className="mt-3 grid gap-3 border-t border-border pt-3 sm:grid-cols-4">
                      <div>
                        <span className="block text-[11px] text-ink-muted">Status</span>
                        <span className="font-mono font-medium text-ink-primary">
                          {generationRun.status}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[11px] text-ink-muted">Model Calls</span>
                        <span className="font-mono tabular-nums text-ink-primary">
                          {generationRun.model_calls}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[11px] text-ink-muted">
                          Tokens (In / Out)
                        </span>
                        <span className="font-mono tabular-nums text-ink-primary">
                          {generationRun.total_input_tokens} /{" "}
                          {generationRun.total_output_tokens}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[11px] text-ink-muted">
                          Est. Cost / Duration
                        </span>
                        <span className="font-mono tabular-nums text-ink-primary">
                          ${generationRun.estimated_cost_usd.toFixed(5)} ·{" "}
                          {formatDurationMs(generationRun.duration_ms)}
                        </span>
                      </div>
                    </div>
                  </details>
                ) : null}
              </div>
            </TabsContent>

            <TabsContent value="json" className="space-y-4">
              <div className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface text-[12px] sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4">
                <div className="px-4 py-3">
                  <span className="block text-[11px] text-ink-muted">Recording ID</span>
                  <span className="font-mono text-ink-primary">{recording.id}</span>
                </div>
                <div className="px-4 py-3">
                  <span className="block text-[11px] text-ink-muted">Authorized Origin</span>
                  <span className="block truncate font-mono text-ink-primary">
                    {recording.authorized_origin}
                  </span>
                </div>
                <div className="px-4 py-3">
                  <span className="block text-[11px] text-ink-muted">Event Pipeline</span>
                  <span className="font-mono tabular-nums text-ink-primary">
                    {recording.event_count} kept ({recording.processing_stats.received_events} raw)
                  </span>
                </div>
                <div className="px-4 py-3">
                  <span className="block text-[11px] text-ink-muted">Privacy Sanitization</span>
                  <span className="inline-flex items-center gap-1 font-mono tabular-nums text-ink-primary">
                    <ShieldCheck
                      className="h-3.5 w-3.5 text-status-success"
                      aria-hidden="true"
                    />
                    <span>
                      {recording.processing_stats.dropped_sensitive_events} dropped ·{" "}
                      {recording.processing_stats.redacted_fields} redacted
                    </span>
                  </span>
                </div>
              </div>

              <div className="rounded-panel border border-border bg-surface px-4 py-3 text-[12px] text-ink-secondary">
                <span className="font-medium text-ink-primary">Start URL: </span>
                <span className="break-all font-mono text-ink-muted">
                  {recording.start_url}
                </span>
              </div>

              <JsonPreview data={recording} filename={`${recording.id}.json`} />
            </TabsContent>
          </Tabs>
        </>
      )}
    </div>
  );
}
