import { apiRequest } from "@/services/api-client";
import type {
  ExecutionListResponse,
  ExecutionRecord,
  ExecutionSummaryReport,
  ExtractedOutput,
} from "@/types/execution";

export const executionsService = {
  list(workflowId?: string): Promise<ExecutionListResponse> {
    const query = workflowId ? `?workflow_id=${encodeURIComponent(workflowId)}` : "";
    return apiRequest<ExecutionListResponse>(`/executions${query}`);
  },

  getById(executionId: string): Promise<ExecutionRecord> {
    return apiRequest<ExecutionRecord>(
      `/executions/${encodeURIComponent(executionId)}`
    );
  },

  cancel(executionId: string): Promise<ExecutionRecord> {
    return apiRequest<ExecutionRecord>(
      `/executions/${encodeURIComponent(executionId)}/cancel`,
      { method: "POST" }
    );
  },

  getOutputs(executionId: string): Promise<ExtractedOutput[]> {
    return apiRequest<ExtractedOutput[]>(
      `/executions/${encodeURIComponent(executionId)}/outputs`
    );
  },

  getSummary(executionId: string): Promise<ExecutionSummaryReport> {
    return apiRequest<ExecutionSummaryReport>(
      `/executions/${encodeURIComponent(executionId)}/summary`
    );
  },
};
