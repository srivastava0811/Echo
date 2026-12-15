import { apiRequest } from "./api-client";
import type { ExecutionListResponse, ExecutionRecord } from "@/types/execution";
import type {
  MonitorCreateRequest,
  MonitorListResponse,
  MonitorRecord,
  MonitorUpdateRequest,
} from "@/types/phase4";

export const monitorsService = {
  list: (status?: string) => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return apiRequest<MonitorListResponse>(`/monitors${qs}`);
  },
  getById: (monitorId: string) =>
    apiRequest<MonitorRecord>(`/monitors/${encodeURIComponent(monitorId)}`),
  create: (payload: MonitorCreateRequest) =>
    apiRequest<MonitorRecord>("/monitors", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  update: (monitorId: string, patch: MonitorUpdateRequest) =>
    apiRequest<MonitorRecord>(`/monitors/${encodeURIComponent(monitorId)}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  remove: (monitorId: string) =>
    apiRequest<void>(`/monitors/${encodeURIComponent(monitorId)}`, {
      method: "DELETE",
    }),
  pause: (monitorId: string) =>
    apiRequest<MonitorRecord>(`/monitors/${encodeURIComponent(monitorId)}/pause`, {
      method: "POST",
    }),
  resume: (monitorId: string) =>
    apiRequest<MonitorRecord>(`/monitors/${encodeURIComponent(monitorId)}/resume`, {
      method: "POST",
    }),
  disable: (monitorId: string) =>
    apiRequest<MonitorRecord>(`/monitors/${encodeURIComponent(monitorId)}/disable`, {
      method: "POST",
    }),
  runNow: (monitorId: string) =>
    apiRequest<ExecutionRecord>(`/monitors/${encodeURIComponent(monitorId)}/run-now`, {
      method: "POST",
    }),
  history: (monitorId: string, limit = 50) =>
    apiRequest<ExecutionListResponse>(
      `/monitors/${encodeURIComponent(monitorId)}/history?limit=${limit}`
    ),
};
