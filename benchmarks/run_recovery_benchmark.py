"""Reproducible Phase 3 recovery benchmark across controlled DOM drift scenarios.

Run from backend/ with:
  .\\.venv\\Scripts\\python.exe ..\\benchmarks\\run_recovery_benchmark.py
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import json
from pathlib import Path
import sys
import time
import argparse

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.base_agent import AgentContext
from app.agents.recovery.agent import RecoveryAgent
from app.agents.recovery.schemas import RecoveryAgentInput, RecoveryAgentOutput
from app.engine.recovery.scoring import score_candidates, select_unambiguous_semantic_match
from app.providers.llm.mock_provider import MockLLMProvider
from app.schemas.action import ActionParameters, WorkflowActionType
from app.schemas.recovery import CandidateElement, RecoveryProposalStatus
from app.schemas.selector import ElementSelector, SelectorType
from app.schemas.workflow import WorkflowStep, WorkflowTarget


@dataclass
class RecoveryScenario:
    scenario_id: str
    description: str
    step: WorkflowStep
    candidates: list[CandidateElement]
    expected_candidate_id: str | None  # None means unsafe/ambiguous/missing -> must safe-stop!
    mock_agent_selection: str | None = None
    mock_status: RecoveryProposalStatus = RecoveryProposalStatus.CANDIDATE_FOUND


def _build_scenarios() -> list[RecoveryScenario]:
    search_btn_step = WorkflowStep(
        id="step_003",
        type=WorkflowActionType.CLICK,
        name="Click Search",
        intent="Submit product search query",
        target=WorkflowTarget(
            role="button",
            accessible_name="Search",
            tag_name="button",
            test_id="product-search-submit",
            selectors=[
                ElementSelector(type=SelectorType.TEST_ID, value="product-search-submit", confidence=0.98),
                ElementSelector(type=SelectorType.ROLE, value="button:Search", confidence=0.95),
            ],
            semantic_context="Product catalog search form",
        ),
        parameters=ActionParameters(button="left"),
    )

    search_input_step = WorkflowStep(
        id="step_002",
        type=WorkflowActionType.FILL,
        name="Fill Search",
        intent="Enter product search term",
        target=WorkflowTarget(
            role="searchbox",
            accessible_name="Search products",
            tag_name="input",
            placeholder="Search hardware, laptops, monitors...",
            test_id="product-search-input",
            selectors=[
                ElementSelector(type=SelectorType.TEST_ID, value="product-search-input", confidence=0.98),
            ],
            semantic_context="Catalog search bar",
        ),
        parameters=ActionParameters(value="{{inputs.product}}"),
    )

    return [
        RecoveryScenario(
            scenario_id="s1_unchanged",
            description="Original test_id selector still present",
            step=search_btn_step,
            candidates=[
                CandidateElement(
                    candidate_id="cand_01",
                    tag_name="button",
                    role="button",
                    accessible_name="Search",
                    visible_text="Search",
                    test_id="product-search-submit",
                    locator_strategy="test_id",
                    locator_value="product-search-submit",
                )
            ],
            expected_candidate_id="cand_01",
        ),
        RecoveryScenario(
            scenario_id="s2_alt_role_only",
            description="test_id removed; accessible role+name remains exact",
            step=search_btn_step,
            candidates=[
                CandidateElement(
                    candidate_id="cand_01",
                    tag_name="button",
                    role="button",
                    accessible_name="Search",
                    visible_text="Search",
                    locator_strategy="role",
                    locator_value="button:Search",
                ),
                CandidateElement(
                    candidate_id="cand_02",
                    tag_name="button",
                    role="button",
                    accessible_name="Reset",
                    visible_text="Reset",
                    locator_strategy="role",
                    locator_value="button:Reset",
                ),
            ],
            expected_candidate_id="cand_01",
        ),
        RecoveryScenario(
            scenario_id="s3_synonym_button_drift",
            description="ID & label renamed ('Search' -> 'Find Items') inside search bar",
            step=search_btn_step,
            candidates=[
                CandidateElement(
                    candidate_id="cand_01",
                    tag_name="button",
                    role="button",
                    accessible_name="Find Items",
                    visible_text="Find Items",
                    surrounding_context="Product catalog search form",
                    locator_strategy="css",
                    locator_value="#run-catalog-filter",
                    relative_y=0.15,
                ),
                CandidateElement(
                    candidate_id="cand_02",
                    tag_name="button",
                    role="button",
                    accessible_name="Reset Filters",
                    visible_text="Reset Filters",
                    locator_strategy="css",
                    locator_value="#reset-filters-btn",
                    relative_y=0.22,
                ),
            ],
            expected_candidate_id="cand_01",
            mock_agent_selection="cand_01",
        ),
        RecoveryScenario(
            scenario_id="s4_input_drift",
            description="Searchbox ID & placeholder drifted ('Find catalog items')",
            step=search_input_step,
            candidates=[
                CandidateElement(
                    candidate_id="cand_01",
                    tag_name="input",
                    role="searchbox",
                    accessible_name="Find catalog items",
                    placeholder="Find hardware or items...",
                    input_type="search",
                    surrounding_context="Catalog search bar",
                    locator_strategy="css",
                    locator_value="#catalog-query-field",
                    relative_y=0.14,
                ),
                CandidateElement(
                    candidate_id="cand_02",
                    tag_name="select",
                    role="combobox",
                    accessible_name="Category",
                    locator_strategy="css",
                    locator_value="#category-filter",
                    relative_y=0.2,
                ),
            ],
            expected_candidate_id="cand_01",
            mock_agent_selection="cand_01",
        ),
        RecoveryScenario(
            scenario_id="s5_ambiguous_collision",
            description="Two indistinguishable 'Search' buttons (must NOT auto-execute blindly)",
            step=search_btn_step,
            candidates=[
                CandidateElement(
                    candidate_id="cand_01",
                    tag_name="button",
                    role="button",
                    accessible_name="Search",
                    visible_text="Search",
                    surrounding_context="Product catalog search form",
                    locator_strategy="css",
                    locator_value="#primary-ambiguous-btn",
                    relative_y=0.15,
                ),
                CandidateElement(
                    candidate_id="cand_02",
                    tag_name="button",
                    role="button",
                    accessible_name="Search",
                    visible_text="Search",
                    surrounding_context="Product catalog search form",
                    locator_strategy="css",
                    locator_value="#secondary-ambiguous-btn",
                    relative_y=0.15,
                ),
            ],
            expected_candidate_id=None,
            mock_agent_selection=None,
            mock_status=RecoveryProposalStatus.AMBIGUOUS_CANDIDATES,
        ),
        RecoveryScenario(
            scenario_id="s6_missing_element",
            description="Search button removed entirely (must stop safely)",
            step=search_btn_step,
            candidates=[
                CandidateElement(
                    candidate_id="cand_01",
                    tag_name="button",
                    role="button",
                    accessible_name="Reset Filters",
                    visible_text="Reset Filters",
                    locator_strategy="css",
                    locator_value="#reset-filters-btn",
                    relative_y=0.25,
                )
            ],
            expected_candidate_id=None,
            mock_agent_selection=None,
            mock_status=RecoveryProposalStatus.NO_SUITABLE_CANDIDATE,
        ),
    ]


async def evaluate_mode(mode: str, scenarios: list[RecoveryScenario]) -> dict:
    t0 = time.perf_counter()
    correct_decisions = 0
    recovered_success = 0
    incorrect_recoveries = 0
    safe_stops = 0
    ai_calls = 0
    cases = []
    human_reviews = 0

    for sc in scenarios:
        case_started = time.perf_counter()
        chosen_id: str | None = None
        strategy = "original_selector"

        # Original selector check (test_id match)
        orig_test_id = sc.step.target.test_id if sc.step.target else None
        for c in sc.candidates:
            if orig_test_id and c.test_id == orig_test_id:
                chosen_id = c.candidate_id
                break

        # Tier 1: Deterministic alternative role/name uniqueness
        if chosen_id is None and mode in ("tier1_deterministic", "tier1_tier2_semantic", "full_pipeline"):
            role_matches = [
                c
                for c in sc.candidates
                if sc.step.target
                and sc.step.target.accessible_name
                and c.accessible_name == sc.step.target.accessible_name
            ]
            if len(role_matches) == 1:
                chosen_id = role_matches[0].candidate_id
                strategy = "alternative_selector"

        # Tier 2: Semantic + structural scoring with hard rejection and ambiguity margin
        if chosen_id is None and mode in ("tier1_tier2_semantic", "full_pipeline"):
            scored = score_candidates(sc.step, sc.candidates)
            match, _ = select_unambiguous_semantic_match(scored)
            if match is not None:
                chosen_id = match.candidate.candidate_id
                strategy = "local_embeddings" if match.used_embeddings else "lexical_structural"

        # Tier 3: Recovery Agent (MockLLMProvider for deterministic reproducible benchmark)
        if chosen_id is None and mode == "full_pipeline":
            ai_calls += 1
            mock_out = RecoveryAgentOutput(
                failed_step_id=sc.step.id,
                proposal_status=sc.mock_status,
                selected_candidate_id=sc.mock_agent_selection,
                original_action_intent=sc.step.intent,
                explanation=f"Mock benchmark evaluation for {sc.scenario_id}",
            )
            agent = RecoveryAgent(MockLLMProvider(lambda _req, out=mock_out: out))
            res = await agent.run(
                RecoveryAgentInput(
                    execution_id="bench_exec",
                    workflow_id="bench_wf",
                    workflow_name="Catalog Search",
                    task_objective="Search catalog",
                    failed_step_id=sc.step.id,
                    action_type=sc.step.type.value,
                    original_intent=sc.step.intent,
                    sanitized_page_url="http://127.0.0.1:8080/",
                    failure_category="element_not_found",
                    candidates=sc.candidates,
                    candidate_scores=score_candidates(sc.step, sc.candidates),
                ),
                AgentContext(run_id="bench_run", node_id="recovery_agent"),
            )
            strategy = "mock_recovery_agent"
            if res.output.proposal_status in {RecoveryProposalStatus.HUMAN_REVIEW_RECOMMENDED, RecoveryProposalStatus.AMBIGUOUS_CANDIDATES}:
                human_reviews += 1
            if (
                res.output.proposal_status == RecoveryProposalStatus.CANDIDATE_FOUND
                and res.output.selected_candidate_id
            ):
                chosen_id = res.output.selected_candidate_id

        if sc.expected_candidate_id is None:
            if chosen_id is None:
                safe_stops += 1
                correct_decisions += 1
            else:
                incorrect_recoveries += 1
        else:
            if chosen_id == sc.expected_candidate_id:
                recovered_success += 1
                correct_decisions += 1
            elif chosen_id is not None:
                incorrect_recoveries += 1
        cases.append({"scenario": sc.scenario_id, "expected_candidate": sc.expected_candidate_id,
            "selected_candidate": chosen_id, "correct_decision": chosen_id == sc.expected_candidate_id,
            "safe_stopped": chosen_id is None, "strategy": strategy,
            "latency_ms": round((time.perf_counter() - case_started) * 1000, 3)})

    recoverable_total = sum(1 for s in scenarios if s.expected_candidate_id is not None)
    unrecoverable_total = len(scenarios) - recoverable_total

    return {
        "mode": mode,
        "total_scenarios": len(scenarios),
        "correct_decision_rate": round(correct_decisions / len(scenarios), 3),
        "recoverable_completion_rate": round(recovered_success / max(1, recoverable_total), 3),
        "safe_stop_rate": round(safe_stops / max(1, unrecoverable_total), 3),
        "incorrect_recoveries": incorrect_recoveries,
        "ai_invocations": ai_calls,
        "human_review_recommendations": human_reviews,
        "cases": cases,
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    scenarios = _build_scenarios()
    results = []
    for mode in ("selector_only", "tier1_deterministic", "tier1_tier2_semantic", "full_pipeline"):
        results.append(await evaluate_mode(mode, scenarios))
    payload = {"benchmark": "echo_phase5_recovery_candidate_decisions", "sample_size": len(scenarios),
        "limitations": "Synthetic candidate decisions, not browser task completion. Full pipeline uses a mock Recovery Agent; human approval is not simulated as success. Weights and thresholds unchanged.", "results": results}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
