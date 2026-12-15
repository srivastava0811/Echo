import { apiRequest } from "./api-client";
import type { AnalyticsDashboardResponse, AnalyticsTimeRange } from "@/types/phase4";

export const analyticsService = {
  getDashboard: (params?: {
    range?: AnalyticsTimeRange;
    workflow_id?: string;
    monitor_id?: string;
    trigger_type?: string;
  }) => {
    const sp = new URLSearchParams();
    if (params?.range) sp.set("range", params.range);
    if (params?.workflow_id) sp.set("workflow_id", params.workflow_id);
    if (params?.monitor_id) sp.set("monitor_id", params.monitor_id);
    if (params?.trigger_type) sp.set("trigger_type", params.trigger_type);
    const qs = sp.toString();
    return apiRequest<AnalyticsDashboardResponse>(`/analytics/dashboard${qs ? `?${qs}` : ""}`);
  },
};
