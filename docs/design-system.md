# Echo Design System — Obsidian Precision

**Version:** `1.5.0`  
**Authoritative Token File:** [`shared/design-tokens.json`](../shared/design-tokens.json)  
**Frontend CSS Layers:** [`frontend/src/styles/tokens.css`](../frontend/src/styles/tokens.css), [`themes.css`](../frontend/src/styles/themes.css), [`animations.css`](../frontend/src/styles/animations.css)  
**Extension CSS Tokens:** [`extension/src/styles/obsidian-tokens.css`](../extension/src/styles/obsidian-tokens.css)

---

## 1. Visual Philosophy

**Obsidian Precision** balances neutral technical surfaces (~70% backgrounds, ~25% supporting neutrals/typography, ~5% violet & semantic accents), Geist typography, and restrained motion so Echo feels like a desktop-class developer tool across both **Dark Mode** and **Light Mode**.

### Core Color Tokens

| Role | Dark Mode | Light Mode | CSS Variable |
| --- | --- | --- | --- |
| Application background | `#0C0C0F` | `#F8F8FA` | `--bg-app` |
| Sidebar background | `#101014` | `#F0F0F4` | `--bg-sidebar` |
| Primary surface | `#141419` | `#FFFFFF` | `--bg-surface` |
| Elevated surface | `#1D1D24` | `#EEEEF3` | `--bg-elevated` |
| Hover surface | `#23232B` | `#E7E7ED` | `--bg-hover` |
| Primary border | `#2B2B35` | `#DDDDE5` | `--border-primary` |
| Strong border | `#3B3B46` | `#C5C5D0` | `--border-strong` |
| Primary accent | `#8B5CF6` | `#7C3AED` | `--accent` |
| Accent hover | `#A78BFA` | `#6D28D9` | `--accent-hover` |
| Primary button fill / ink | `#7C3AED` / `#FFFFFF` | `#7C3AED` / `#FFFFFF` | `--accent-button-bg` / `--accent-button-fg` |
| Primary text | `#F4F4F5` | `#18181B` | `--text-primary` |
| Secondary text | `#A1A1AA` | `#52525B` | `--text-secondary` |
| Muted text | `#85858F` | `#71717A` | `--text-muted` |
| Success | `#34D399` | `#047857` | `--status-success` |
| Warning | `#FBBF24` | `#B45309` | `--status-warning` |
| Error | `#F87171` | `#DC2626` | `--status-error` |
| Information | `#60A5FA` | `#2563EB` | `--status-info` |

### Accessibility & Glassmorphism Rules

- **WCAG 2.2 AA**: Primary buttons always pair `--accent-button-bg` (`#7C3AED`) with `#FFFFFF` (`5.71:1` contrast). Status indicators always combine color with Lucide icons and explicit text labels.
- **Moderate Glassmorphism**: Reserved strictly for the sticky header (`12px` blur), popovers/toasts/tooltips (`14px` blur), modal dialogs (`20px` blur), and the floating extension overlay (`10px` blur), with `@supports not (backdrop-filter: ...)` solid fallbacks. Data tables and event timelines remain solid for crisp readability.
- **Motion**: `140ms`–`200ms` transitions with full `@media (prefers-reduced-motion: reduce)` compliance.

---

## 2. Future Workflow Canvas Specification (Phase 3 — n8n-Inspired)

The **Workflow Canvas** visualizes and edits the declarative browser automation steps defined by `WorkflowDefinition` (`shared/schemas/workflow_definition.schema.json`) using `@xyflow/react`.

### Canvas & Node Conventions

- **Canvas Background**: `--canvas-bg` (`#0C0C0F` dark / `#F4F4F7` light) with subtle dotted grid (`--canvas-grid-dot`).
- **Node Geometry**: Compact rectangular nodes (`240px–280px` wide, `10px` panel radius, `1px solid var(--canvas-node-border)`, solid `--canvas-node-bg`), left/top input handle and right/bottom output handle.
- **Node Contents**:
  1. Left `3px` category color bar + action-specific Lucide icon (`16px`).
  2. Step title (`13px`, weight `600`) and single-line selector/URL subtitle (`11px` Geist Mono).
  3. Validation indicator (`valid` / `warning` / `error`) and execution status pill (kept visually distinct from action-category colors).
  4. Hover/selected contextual toolbar (Inspect, Duplicate, Disable, Delete).

### Action-Category Palette

| Action Category | Examples | Token / Color |
| --- | --- | --- |
| Navigation | `navigate` | `--status-info` (Blue) |
| Browser Interaction | `click`, `fill`, `select`, `check`, `radio`, `submit`, `scroll` | `--accent` (Violet) or Neutral |
| Data Extraction | `extract` | `--canvas-cat-teal` (`#2DD4BF` dark / `#0D9488` light) |
| Conditions / Waits | `wait`, validation assertions | `--status-warning` (Amber) |
| Outputs | Workflow outputs | `--status-success` (Green) |
| Errors / Fallbacks | Failure handlers | `--status-error` (Red) |

### Edges & Properties Inspector

- **Edges**: Smooth cubic Bezier connectors (`1.5px` `--canvas-edge`), highlighting in `--canvas-edge-active` when selected or actively executing.
- **Right Properties Inspector**: Displays step inputs (`{{inputs.<id>}}`), target element metadata, alternative selectors, expected outcomes, approval requirements, and recovery policy without overlapping the main node graph.

---

## 3. Future Agent Execution Canvas Specification (Phase 3 — n8n-Inspired)

The **Agent Execution Canvas** is distinct from the Workflow Canvas: it visualizes how Echo's internal orchestration system and AI agents process a recording or execute a workflow run in real time.

### Conceptual Execution DAG

```text
Recording Input
       |
       v
Deterministic Orchestrator
       |
       v
Interpreter Agent
       |
       v
Workflow Builder Agent
       |
       v
Schema Validation
       |
       v
User Review and Approval
       |
       v
Playwright Execution Engine
       |
       v
Action Successful?
       |
       +--- Yes ---> Continue Execution ---> Results and Analytics
       |
       +--- No ----> Deterministic Recovery (Tier 1)
                           |
                           v
                     Semantic Recovery (Tier 2)
                           |
                           v
                     Recovery Agent (Tier 3)
                           |
                           v
                     Validation / Approval
                           |
                           v
                     Retry or Stop ---> Results and Analytics
```

> **Conditional Execution Rule**: Recovery nodes (`Deterministic Recovery`, `Semantic Recovery`, `Recovery Agent`) MUST render as inactive/standby unless an action actually fails and triggers recovery, reflecting true runtime execution paths.

### Execution States (10 Canonical States)

| State | Visual Indicator | Token Mapping |
| --- | --- | --- |
| `pending` | Neutral dashed border + clock icon | `--status-neutral` |
| `queued` | Neutral solid border + queue icon | `--status-neutral` |
| `running` | Violet border + active animated edge + spinner | `--accent` / `--accent-subtle-bg` |
| `completed` | Emerald border + check icon | `--status-success` |
| `failed` | Red border + alert icon | `--status-error` |
| `retrying` | Amber border + retry icon + attempt badge | `--status-warning` |
| `awaiting_approval` | Amber highlight + shield/pause icon | `--status-warning` |
| `skipped` | Muted opacity (`0.55`) + skip icon | `--text-muted` |
| `cancelled` | Muted red/gray + stop icon | `--status-neutral` |
| `standby` | Dotted border (`0.7` opacity) for conditional recovery nodes | `--border-primary` |

### Agent Node Schema & Inspector Rules

Each Agent Node displays:
- Agent name, Lucide icon, and concise responsibility label.
- Current state badge, active processing stage, start time, and tabular duration (`ms` / `s`).
- Sanitized input summary and output summary, error message (if failed), and retry count.
- Model identifier (e.g., Gemini model name), token counts, and clearly labeled **estimated** vs **actual** API cost (where available).

**Real-Time Event Transport & Security**:
- Live updates in Phase 3 must consume real backend **Server-Sent Events (SSE)** or **WebSockets** (`execution_id` stream)—never fabricated client timers or simulated agent traces.
- The **Agent Inspector Panel** may show sanitized inputs, structured outputs, tool invocation summaries, concise decision explanations, validation results, and latency/token metrics, and MUST NEVER expose raw hidden model chain-of-thought, private system prompts, API keys, or unredacted user credentials.
