export type RecordingStatus =
  | "idle"
  | "recording"
  | "paused"
  | "processing"
  | "completed"
  | "error";

export type BrowserEventType =
  | "click"
  | "input"
  | "select"
  | "checkbox"
  | "radio"
  | "navigate"
  | "submit"
  | "scroll"
  | "extract";

export type SelectorType =
  | "role"
  | "label"
  | "test_id"
  | "placeholder"
  | "text"
  | "css";

export interface ElementSelector {
  type: SelectorType;
  value: string;
  confidence: number;
}

export interface ParentElementSummary {
  tag_name: string;
  id?: string | null;
  role?: string | null;
  accessible_name?: string | null;
}

export interface ElementMetadata {
  tag_name: string;
  element_id?: string | null;
  role?: string | null;
  accessible_name?: string | null;
  associated_label?: string | null;
  placeholder?: string | null;
  input_type?: string | null;
  name_attr?: string | null;
  visible_text?: string | null;
  test_id?: string | null;
  surrounding_context?: string | null;
  parent?: ParentElementSummary | null;
  selectors: ElementSelector[];
}

export interface RecordedEventParameters {
  extraction?: RecordedExtraction;
  value?: string | null;
  selected_value?: string | null;
  selected_label?: string | null;
  checked?: boolean | null;
  url?: string | null;
  scroll_x?: number | null;
  scroll_y?: number | null;
  scroll_direction?: "up" | "down" | "left" | "right" | null;
  submit_method?: string | null;
  trigger_event_id?: string | null;
  button?: "left" | "middle" | "right" | null;
}

export interface RecordedExtraction {
  collection_selector: string;
  collection_container?: string | null;
  collection_alternatives?: string[];
  fields: Record<string, string>;
  field_specs: Record<string, { type: "text" | "integer" | "number" | "currency" | "boolean" | "url" | "date"; required: boolean; evidence: "observed"; selector_alternatives: string[]; currency?: string; unit?: string; label?: string }>;
  identity_field?: string | null;
  confirmed: boolean;
}

export interface BrowserEvent {
  structural_context?: { container_tag: string; container_selector?: string | null; nearby_heading?: string | null; child_tags: string[] } | null;
  id: string;
  recording_id: string;
  sequence_number: number;
  timestamp: string;
  type: BrowserEventType;
  page_url: string;
  page_title?: string | null;
  element?: ElementMetadata | null;
  selectors: ElementSelector[];
  parameters: RecordedEventParameters;
  semantic_context?: string | null;
}

export interface RecordingCreateRequest {
  schema_version: "1.0.0";
  id?: string;
  name: string;
  description?: string;
  authorized_origin: string;
  start_url: string;
  started_at: string;
  completed_at?: string;
  duration_ms: number;
  user_confirmed_submission: boolean;
  events: BrowserEvent[];
}

export interface RecordingSessionResponse {
  schema_version: "1.0.0";
  id: string;
  name: string;
  status: RecordingStatus;
  event_count: number;
  duration_ms: number;
}

export interface RecordingSessionState {
  status: RecordingStatus;
  recordingId: string | null;
  recordingName: string;
  authorizedTabId: number | null;
  authorizedOrigin: string | null;
  startUrl: string | null;
  startedAt: string | null;
  completedAt: string | null;
  accumulatedDurationMs: number;
  lastResumedAtMs: number | null;
  events: BrowserEvent[];
  submittedRecordingId: string | null;
  errorMessage: string | null;
}

export type ExtensionMessage =
  | { type: "GET_STATE" }
  | { type: "START_RECORDING"; tabId?: number; url?: string; name?: string }
  | { type: "PAUSE_RECORDING" }
  | { type: "RESUME_RECORDING" }
  | { type: "STOP_RECORDING" }
  | { type: "CANCEL_RECORDING" }
  | { type: "CLEAR_RECORDING" }
  | { type: "RENAME_RECORDING"; name: string }
  | {
      type: "SUBMIT_RECORDING";
      name: string;
      description?: string;
      userConfirmed: boolean;
    }
  | { type: "RECORD_EVENT"; event: Omit<BrowserEvent, "recording_id" | "sequence_number"> }
  | { type: "STATE_UPDATED"; state: RecordingSessionState; tabAuthorized?: boolean };
