export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: unknown;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}

export interface BackendHealth {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  database_status: string;
  recording_count: number;
  workflow_count?: number;
  execution_count?: number;
  ai_configured?: boolean;
  ai_model?: string | null;
  playwright_browser?: string;
  allowed_demo_origins: string[];
  allowed_execution_origins?: string[];
  max_recording_payload_bytes: number;
  max_recording_events: number;
  timestamp: string;
}
