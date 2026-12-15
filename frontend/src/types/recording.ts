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
  extraction?: { collection_selector: string; fields: Record<string, string>; field_specs: Record<string, { type: string; required: boolean }>; confirmed: boolean };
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

export interface ProcessingStats {
  received_events: number;
  normalized_events: number;
  filtered_events: number;
  redacted_fields: number;
  dropped_sensitive_events: number;
}

export interface RecordingSummary {
  schema_version: "1.0.0";
  id: string;
  name: string;
  description?: string | null;
  status: RecordingStatus;
  authorized_origin: string;
  start_url: string;
  created_at: string;
  duration_ms: number;
  event_count: number;
}

export interface RecordingSession extends RecordingSummary {
  started_at: string;
  completed_at?: string | null;
  events: BrowserEvent[];
  processing_stats: ProcessingStats;
}

export interface RecordingListResponse {
  items: RecordingSummary[];
  total: number;
}
