import { apiRequest } from "@/services/api-client";
import type { ExecutionRecord, ExecutionRequest } from "@/types/execution";
import type { GenerationRunRecord, GenerationStartResponse } from "@/types/events";
import type {
  WorkflowListResponse,
  WorkflowPatchRequest,
  WorkflowRecord,
  WorkflowDefinition,
  WorkflowValidationResult,
} from "@/types/workflow";

export const workflowsService = {
  validate(definition: WorkflowDefinition): Promise<WorkflowValidationResult> {
    return apiRequest<WorkflowValidationResult>("/workflows/validate", { method: "POST", body: JSON.stringify(definition) });
  },
  startGeneration(recordingId: string): Promise<GenerationStartResponse> {
    return apiRequest<GenerationStartResponse>(
      `/recordings/${encodeURIComponent(recordingId)}/generate`,
      { method: "POST", timeoutMs: 15000 }
    );
  },

  getGenerationRun(generationId: string): Promise<GenerationRunRecord> {
    return apiRequest<GenerationRunRecord>(
      `/generations/${encodeURIComponent(generationId)}`
    );
  },

  cancelGeneration(generationId: string): Promise<GenerationRunRecord> {
    return apiRequest<GenerationRunRecord>(
      `/generations/${encodeURIComponent(generationId)}/cancel`,
      { method: "POST" }
    );
  },

  list(): Promise<WorkflowListResponse> {
    return apiRequest<WorkflowListResponse>("/workflows");
  },

  getById(workflowId: string): Promise<WorkflowRecord> {
    return apiRequest<WorkflowRecord>(
      `/workflows/${encodeURIComponent(workflowId)}`
    );
  },

  update(workflowId: string, patch: WorkflowPatchRequest): Promise<WorkflowRecord> {
    return apiRequest<WorkflowRecord>(
      `/workflows/${encodeURIComponent(workflowId)}`,
      {
        method: "PATCH",
        body: JSON.stringify(patch),
      }
    );
  },

  approve(workflowId: string): Promise<WorkflowRecord> {
    return apiRequest<WorkflowRecord>(
      `/workflows/${encodeURIComponent(workflowId)}/approve`,
      {
        method: "POST",
        body: JSON.stringify({ approved: true }),
      }
    );
  },

  reject(workflowId: string, reason?: string): Promise<WorkflowRecord> {
    return apiRequest<WorkflowRecord>(
      `/workflows/${encodeURIComponent(workflowId)}/reject`,
      {
        method: "POST",
        body: JSON.stringify({ reason }),
      }
    );
  },

  duplicate(workflowId: string): Promise<WorkflowRecord> {
    return apiRequest<WorkflowRecord>(
      `/workflows/${encodeURIComponent(workflowId)}/duplicate`,
      { method: "POST" }
    );
  },

  deleteById(workflowId: string): Promise<void> {
    return apiRequest<void>(
      `/workflows/${encodeURIComponent(workflowId)}`,
      { method: "DELETE" }
    );
  },

  execute(workflowId: string, payload: ExecutionRequest): Promise<ExecutionRecord> {
    return apiRequest<ExecutionRecord>(
      `/workflows/${encodeURIComponent(workflowId)}/execute`,
      {
        method: "POST",
        body: JSON.stringify(payload),
        timeoutMs: 15000,
      }
    );
  },
};
