# Echo Agent Architecture

Echo separates **intelligence (AI agents)** from **control flow (deterministic orchestrator)** and **browser action execution (Playwright engine)**.

## Core Principles

1. **Deterministic Orchestrator (`EchoOrchestrator`)**: Coordinates stages, bounded retries, cancellations, SQLite state persistence, security policy checks, and SSE event broadcasting. No LLM acts as the orchestrator.
2. **Typed Structured Communication**: Every agent inherits `BaseEchoAgent[InputT, OutputT]`, enforces JSON-schema structured generation via `BaseLLMProvider`, validates domain constraints in `validate_domain_output`, and emits real `ExecutionEvent` records.
3. **Replaceable Providers (`backend/app/providers/llm/`)**:
   - `GeminiLLMProvider`: Google GenAI SDK provider supporting `gemini-3.5-flash` (configurable via `GEMINI_MODEL`), request timeouts, rate-limit retries, token counts, and estimated costs (`cost_is_estimated=true`).
   - `MockLLMProvider`: Deterministic test provider strictly scoped to automated tests.
4. **Untrusted Webpage Boundary**: Recorded DOM text, attributes, URLs, and titles are sanitized before prompt construction and explicitly marked as untrusted data.

## Generation Agents

### Interpreter Agent (`app/agents/interpreter/`)
- **Inputs**: Compact sanitized `RecordingSession` projection (`InterpreterInput`).
- **Outputs**: `InterpretationResult` containing `task_objective`, `suggested_workflow_name`, `description`, `InterpretedAction[]` (`demonstrated` / `inferred` / `proposed`), `CandidateVariable[]`, `ExpectedOutcomeSpec[]`, `CandidateOutput[]`, warnings, and ambiguities.
- **Validation**: Drops hallucinated event IDs and rejects references to undeclared variable IDs.

### Workflow Builder Agent (`app/agents/workflow_builder/`)
- **Inputs**: `WorkflowBuilderInput` (validated `InterpretationResult`, sanitized events, supported actions).
- **Outputs**: `WorkflowBuilderDraft` (steps, typed `inputs`, `outputs`).
- **Trusted Security Assembly (`assemble_trusted_workflow`)**: `PermissionPolicy` is intentionally excluded from LLM output and constructed strictly by backend policy from `session.authorized_origin` and `settings.allowed_execution_origins`.

## Conditional Runtime Agents

- **Recovery Agent (`app/agents/recovery/`)**: Implemented using `RecoveryAgentInput`/`RecoveryAgentOutput`. Invoked within policy budgets when deterministic alternatives and Tier 2 candidate matching are insufficient. It can select only a supplied candidate identity or recommend review. The Recovery Manager owns permission checks, retries, outcome validation and verified repair persistence.
- **Reporter Agent (`app/agents/reporter/`)**: Implemented using `ReporterInput`/`ReporterStructuredOutput`. Receives validated outputs, sources, recovery evidence and compatible historical differences when reporting policy permits an AI call. The reporting service also supports deterministic summaries without invoking the agent.

Generation, AI recovery and AI reports require Gemini credentials and network access. Ordinary browser actions, compilation, comparison, scheduling and notification evaluation are deterministic services, not agents. Optional local embedding support is distinct from these four agents and was not installed in the verified environment. Extraction-field repair currently uses observed alternatives or user correction rather than general AI-generated selectors.
