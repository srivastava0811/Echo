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
  allowed_demo_origins: string[];
  max_recording_payload_bytes: number;
  max_recording_events: number;
  timestamp: string;
}
