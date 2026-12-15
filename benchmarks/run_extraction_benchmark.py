"""Real Chromium extraction contract benchmark against known synthetic ground truth."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import time
import subprocess
import hashlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from playwright.async_api import async_playwright
from tests.test_phase5_extraction import base_workflow, extraction_scenarios
from app.engine.actions.base import ActionExecutionContext
from app.engine.actions.data_actions import handle_extract
from app.schemas.action import ActionParameters


BASELINE_REF = "e01b7576106ae2c12dbbc54e29e0e94434bbaf2f"


async def evaluate(handler=handle_extract):
    cases = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.route("http://localhost:8080/**", lambda route: route.fulfill(body="<main></main>"))
        await page.goto("http://localhost:8080/")
        for name, html, expected_valid, _ in extraction_scenarios():
            wf = base_workflow(); wf.settings.self_healing = True
            params = ActionParameters(output_key="records", collection_selector=".record", collection_container="#collection",
                fields={"id": ".id", "price": ".price", "note": ".note"}, identity_field="id", allow_empty=name == "valid_empty",
                empty_state_selector="#empty-state" if name == "valid_empty" else None,
                field_specs={"price": {"type": "currency", "currency": "USD", "evidence": "observed", "selector_alternatives": [".new-price", "[data-price]"]}, "note": {"required": False}})
            wf.steps[1].parameters = params
            await page.set_content('<section id="collection" style="min-height:1px">' + html + '</section>' + ('<p id="empty-state">No records</p>' if name == "valid_empty" else ''))
            ctx = ActionExecutionContext(execution_id="benchmark", workflow=wf, step=wf.steps[1], resolved_parameters=params,
                permissions=wf.permissions, page=page, timeout_ms=1000, allowed_origins={"http://localhost:8080"})
            started = time.perf_counter()
            output = (await handler(ctx)).extracted_output
            correct_fields = sum(row.get("id") == "a" and row.get("price") == 12.5 for row in output.value) if output.valid else 0
            cases.append({"scenario": name, "expected_valid": expected_valid, "actual_valid": output.valid,
                "correct_decision": output.valid == expected_valid, "completeness": output.completeness,
                "normalized_records_correct": correct_fields, "validated_record_count": len(output.value) if output.valid else 0,
                "validated_repair_count": len(output.repairs) if output.valid else 0,
                "candidate_repair_count": len(output.repairs), "errors": output.field_errors,
                "latency_ms": round((time.perf_counter() - started) * 1000, 3)})
        await browser.close()
    return {"benchmark": "echo_phase5_real_dom_extraction", "sample_size": len(cases), "cases": cases,
        "correct_validation_decisions": sum(c["correct_decision"] for c in cases),
        "incorrect_acceptances": sum(c["actual_valid"] and not c["expected_valid"] for c in cases),
        "safe_failure_detections": sum(not c["actual_valid"] and not c["expected_valid"] for c in cases),
        "required_field_and_type_accuracy_on_validated_records": {"correct": sum(c["normalized_records_correct"] for c in cases), "total": sum(c["validated_record_count"] for c in cases)},
        "limitations": "Eleven controlled regression fixtures, same cases as extraction tests. Not an independent generalization dataset. No AI invoked."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--output", type=Path); parser.add_argument("--compare-baseline", action="store_true"); args = parser.parse_args()
    result = asyncio.run(evaluate())
    if args.compare_baseline:
        # Frozen first-party code is replayed, without checking out or changing the workspace.
        source = subprocess.check_output(["git", "show", f"{BASELINE_REF}:backend/app/engine/actions/data_actions.py"], cwd=ROOT).decode("utf-8")
        namespace = {"__name__": "echo_original_extractor_benchmark"}
        exec(compile(source, "original_extractor.py", "exec"), namespace)
        baseline = asyncio.run(evaluate(namespace["handle_extract"]))
        baseline["label"] = "Original extractor with Phase 5 validation requirements; typed metadata was not supported originally."
        result["baseline"] = baseline
        result["baseline_ref"] = BASELINE_REF
        result["baseline_source_sha256"] = hashlib.sha256(source.encode()).hexdigest()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
