"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  Download,
  GitBranch,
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
  const unsubRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    return () => {
      unsubRef.current?.();
    };
  }, []);

  async function handleGenerateWorkflow() {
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
                notify({ title: "Workflow draft generated", tone: "success" });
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
  }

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

  return (
    <div className="space-y-6">
      <div>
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
          <header className="space-y-4 border-b border-border pb-5">
            <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.02em] text-ink-primary">
                    {recording.name}
                  </h1>
                  <StatusIndicator status={recording.status} />
                </div>
                {recording.description ? (
                  <p className="mt-1.5 max-w-2xl text-[14px] text-ink-secondary">
                    {recording.description}
                  </p>
                ) : null}
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                <Button
                  size="sm"
                  onClick={() => void handleGenerateWorkflow()}
                  disabled={generating}
                  data-testid="generate-workflow-btn"
                >
                  {generating ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  <span>{generating ? "Generating..." : "Generate Workflow"}</span>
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

            <div className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface text-[12px] sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-5">
              <div className="px-4 py-2.5">
                <span className="block text-[11px] text-ink-muted">Recording ID</span>
                <span className="font-mono text-ink-primary">{recording.id}</span>
              </div>
              <div className="px-4 py-2.5">
                <span className="block text-[11px] text-ink-muted">Authorized Origin</span>
                <span className="block truncate font-mono text-ink-primary">
                  {recording.authorized_origin}
                </span>
              </div>
              <div className="px-4 py-2.5">
                <span className="block text-[11px] text-ink-muted">Duration</span>
                <span className="font-mono tabular-nums text-ink-primary">
                  {formatDurationMs(recording.duration_ms)}
                </span>
              </div>
              <div className="px-4 py-2.5">
                <span className="block text-[11px] text-ink-muted">Events</span>
                <span className="font-mono tabular-nums text-ink-primary">
                  {recording.event_count} ({recording.processing_stats.received_events} raw)
                </span>
              </div>
              <div className="px-4 py-2.5">
                <span className="block text-[11px] text-ink-muted">Sanitization</span>
                <span className="inline-flex items-center gap-1 font-mono tabular-nums text-ink-primary">
                  <ShieldCheck className="h-3.5 w-3.5 text-status-success" aria-hidden="true" />
                  <span>
                    {recording.processing_stats.dropped_sensitive_events} dropped ·{" "}
                    {recording.processing_stats.redacted_fields} redacted
                  </span>
                </span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-[12px] text-ink-muted">
              <span className="tabular-nums">
                Created: {formatTimestamp(recording.created_at)}
              </span>
              <span className="truncate font-mono">
                Start URL: {recording.start_url}
              </span>
            </div>
          </header>

          <Tabs value={activeTab} onValueChange={setActiveTab}>
            <TabsList>
              <TabsTrigger value="inspector">
                Interaction Inspector ({recording.events.length})
              </TabsTrigger>
              <TabsTrigger value="generation">
                Agent Generation Canvas
              </TabsTrigger>
              <TabsTrigger value="json">Structured JSON</TabsTrigger>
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
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-border bg-surface px-4 py-3">
                  <div>
                    <p className="text-[13px] font-semibold text-ink-primary">
                      Workflow Generation Pipeline
                    </p>
                    <p className="text-[12px] text-ink-secondary">
                      Deterministic Orchestrator running Interpreter Agent and Workflow Builder Agent.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {generating ? (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => void handleCancelGeneration()}
                      >
                        <Square className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Cancel</span>
                      </Button>
                    ) : null}
                    {generationRun?.workflow_id ? (
                      <Button size="sm" asChild>
                        <Link href={`/workflows/${encodeURIComponent(generationRun.workflow_id)}`}>
                          <span>Review Draft Workflow</span>
                          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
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

                {generationRun ? (
                  <div className="grid gap-3 rounded-panel border border-border bg-surface px-4 py-3 text-[12px] sm:grid-cols-4">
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
                      <span className="block text-[11px] text-ink-muted">Tokens (In / Out)</span>
                      <span className="font-mono tabular-nums text-ink-primary">
                        {generationRun.total_input_tokens} / {generationRun.total_output_tokens}
                      </span>
                    </div>
                    <div>
                      <span className="block text-[11px] text-ink-muted">Est. Cost / Duration</span>
                      <span className="font-mono tabular-nums text-ink-primary">
                        ${generationRun.estimated_cost_usd.toFixed(5)} ·{" "}
                        {formatDurationMs(generationRun.duration_ms)}
                      </span>
                    </div>
                  </div>
                ) : null}

                <AgentExecutionCanvas
                  title="Generation Pipeline"
                  nodeSpecs={GENERATION_PIPELINE_NODES}
                  events={generationEvents}
                  layoutSeed={`${recording.authorized_origin}:${recording.id}`}
                />
              </div>
            </TabsContent>

            <TabsContent value="json">
              <JsonPreview data={recording} filename={`${recording.id}.json`} />
            </TabsContent>
          </Tabs>
        </>
      )}
    </div>
  );
}
