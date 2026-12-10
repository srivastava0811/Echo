import type { ElementSelector } from "./recording";

export type WorkflowStatus = "draft" | "validated" | "active" | "archived";

export type WorkflowActionType =
  | "navigate"
  | "click"
  | "fill"
  | "select"
  | "check"
  | "uncheck"
  | "radio"
  | "submit"
  | "scroll"
  | "wait"
  | "extract";

export interface WorkflowInputVariable {
  id: string;
  name: string;
  type: "string" | "number" | "boolean" | "enum";
  description?: string | null;
  required: boolean;
  default?: string | number | boolean | null;
  enum_values?: string[] | null;
}

export interface WorkflowStep {
  id: string;
  type: WorkflowActionType;
  name: string;
  intent: string;
  target?: {
    role?: string | null;
    accessible_name?: string | null;
    selectors: ElementSelector[];
    semantic_context?: string | null;
  } | null;
  parameters: Record<string, unknown>;
  next_step?: string | null;
}

export interface WorkflowDefinition {
  schema_version: "1.0.0";
  id: string;
  version: number;
  name: string;
  description: string;
  status: WorkflowStatus;
  inputs: WorkflowInputVariable[];
  steps: WorkflowStep[];
}
