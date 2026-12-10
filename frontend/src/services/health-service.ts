import { apiRequest } from "@/services/api-client";
import type { BackendHealth } from "@/types/api";

export async function getBackendHealth(): Promise<BackendHealth> {
  return apiRequest<BackendHealth>("/health", { method: "GET" });
}
