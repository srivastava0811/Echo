"""Generate authoritative JSON Schema files into shared/schemas/ from Pydantic models."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
SHARED_SCHEMAS_DIR = ROOT_DIR / "shared" / "schemas"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from pydantic import BaseModel  # noqa: E402

from app.schemas import (  # noqa: E402
    BrowserEvent,
    ElementMetadata,
    ElementSelector,
    ExecutionEvent,
    ExecutionRecord,
    ExecutionResult,
    RecordingCreateRequest,
    RecordingSession,
    ResultSnapshot,
    WorkflowDefinition,
    WorkflowRecord,
)

SCHEMA_TARGETS: dict[str, type[BaseModel]] = {
    "recording_session.schema.json": RecordingSession,
    "recording_create_request.schema.json": RecordingCreateRequest,
    "browser_event.schema.json": BrowserEvent,
    "element_metadata.schema.json": ElementMetadata,
    "element_selector.schema.json": ElementSelector,
    "workflow_definition.schema.json": WorkflowDefinition,
    "workflow_record.schema.json": WorkflowRecord,
    "execution_result.schema.json": ExecutionResult,
    "execution_record.schema.json": ExecutionRecord,
    "execution_event.schema.json": ExecutionEvent,
    "result_snapshot.schema.json": ResultSnapshot,
}


def generate_all_schemas(output_dir: Path = SHARED_SCHEMAS_DIR) -> list[Path]:
    """Export sorted, deterministic JSON Schema files for every core model."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written_files: list[Path] = []
    for filename, model in SCHEMA_TARGETS.items():
        schema: dict[str, Any] = model.model_json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        target_path = output_dir / filename
        target_path.write_text(
            json.dumps(schema, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        written_files.append(target_path)
    return written_files


if __name__ == "__main__":
    paths = generate_all_schemas()
    for path in paths:
        print(f"Generated {path.relative_to(ROOT_DIR)}")
