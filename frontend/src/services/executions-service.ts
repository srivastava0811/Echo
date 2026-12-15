import { apiRequest } from "@/services/api-client";
import type {
  ExecutionReport,
  PendingRecoveryApproval,
  RecoveryAttemptRecord,
  RecoveryDecisionRequest,
  ReportGenerateRequest,
  SnapshotComparisonResult,
} from "@/types/phase3";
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

  getRecoveryAttempts(executionId: string): Promise<RecoveryAttemptRecord[]> {
    return apiRequest<RecoveryAttemptRecord[]>(
      `/executions/${encodeURIComponent(executionId)}/recovery`
    );
  },

  getPendingRecovery(executionId: string): Promise<PendingRecoveryApproval | null> {
    return apiRequest<PendingRecoveryApproval | null>(
      `/executions/${encodeURIComponent(executionId)}/recovery/pending`
    );
  },

  submitRecoveryDecision(
    executionId: string,
    payload: RecoveryDecisionRequest
  ): Promise<PendingRecoveryApproval> {
    return apiRequest<PendingRecoveryApproval>(
      `/executions/${encodeURIComponent(executionId)}/recovery/decision`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  getComparison(executionId: string): Promise<SnapshotComparisonResult> {
    return apiRequest<SnapshotComparisonResult>(
      `/executions/${encodeURIComponent(executionId)}/comparison`
    );
  },

  getReport(executionId: string): Promise<ExecutionReport> {
    return apiRequest<ExecutionReport>(
      `/executions/${encodeURIComponent(executionId)}/report`
    );
  },

  getExistingReport(executionId: string): Promise<ExecutionReport> {
    return apiRequest<ExecutionReport>(
      `/executions/${encodeURIComponent(executionId)}/report?generate_if_missing=false`
    );
  },

  generateReport(
    executionId: string,
    payload: ReportGenerateRequest
  ): Promise<ExecutionReport> {
    return apiRequest<ExecutionReport>(
      `/executions/${encodeURIComponent(executionId)}/report`,
      {
        method: "POST",
        body: JSON.stringify(payload),
        timeoutMs: 30000,
      }
    );
  },
};
