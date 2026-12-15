"""Tier 2 Semantic Recovery: local semantic/lexical scoring with hard rejection rules."""

from __future__ import annotations

import importlib
import math
import re
from functools import lru_cache
from typing import Any, Iterable

from app.engine.recovery.validation import is_action_compatible_with_candidate
from app.schemas.recovery import CandidateElement, ScoredCandidate
from app.schemas.workflow import WorkflowStep

# Optional local embedding model (all-MiniLM-L6-v2) cached lazily if installed;
# falls back cleanly to zero-dependency lexical + synonym similarity when absent.
_EMBEDDING_MODEL: Any = None
_EMBEDDING_LOAD_ATTEMPTED = False

_SYNONYM_GROUPS: list[set[str]] = [
    {"search", "find", "lookup", "query", "seek", "browse", "filter"},
    {"submit", "go", "apply", "run", "confirm", "send", "enter", "execute"},
    {"product", "item", "catalog", "goods", "merchandise"},
    {"category", "group", "type", "department", "filter"},
    {"sort", "order", "arrange", "rank"},
    {"close", "dismiss", "cancel", "exit"},
    {"details", "view", "open", "inspect", "info"},
]


def _expand_tokens(text: str) -> set[str]:
    base = {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 1}
    expanded = set(base)
    for token in list(base):
        for group in _SYNONYM_GROUPS:
            if token in group:
                expanded.update(group)
    return expanded


def _trigrams(text: str) -> set[str]:
    clean = re.sub(r"\s+", " ", text.lower().strip())
    if len(clean) < 3:
        return {clean} if clean else set()
    return {clean[i : i + 3] for i in range(len(clean) - 2)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _try_get_embedder() -> Any:
    global _EMBEDDING_MODEL, _EMBEDDING_LOAD_ATTEMPTED
    if _EMBEDDING_LOAD_ATTEMPTED:
        return _EMBEDDING_MODEL
    _EMBEDDING_LOAD_ATTEMPTED = True
    try:
        st_module = importlib.import_module("sentence_transformers")
        sentence_transformer_cls = getattr(st_module, "SentenceTransformer")
        _EMBEDDING_MODEL = sentence_transformer_cls(
            "all-MiniLM-L6-v2", local_files_only=True
        )
    except Exception:
        _EMBEDDING_MODEL = None
    return _EMBEDDING_MODEL


def _cosine_similarity(v1: Iterable[float], v2: Iterable[float]) -> float:
    l1 = list(v1)
    l2 = list(v2)
    dot = sum(a * b for a, b in zip(l1, l2))
    n1 = math.sqrt(sum(a * a for a in l1))
    n2 = math.sqrt(sum(b * b for b in l2))
    if n1 == 0.0 or n2 == 0.0:
        return 0.0
    return max(0.0, min(1.0, float(dot / (n1 * n2))))


def _text_similarity(query: str, candidate_text: str) -> tuple[float, bool]:
    if not query.strip() or not candidate_text.strip():
        return 0.0, False
    embedder = _try_get_embedder()
    if embedder is not None:
        try:
            return _cosine_similarity(_embedding(query[:1500]), _embedding(candidate_text[:1500])), True
        except Exception:
            pass
    tok_sim = _jaccard(_expand_tokens(query), _expand_tokens(candidate_text))
    tri_sim = _jaccard(_trigrams(query), _trigrams(candidate_text))
    return min(1.0, round(0.68 * tok_sim + 0.32 * tri_sim, 4)), False


@lru_cache(maxsize=512)
def _embedding(text: str):
    model = _try_get_embedder()
    return tuple(float(v) for v in model.encode([text], normalize_embeddings=True)[0])


def _build_target_query(step: WorkflowStep) -> str:
    parts = [step.name, step.intent]
    if step.target:
        for val in (
            step.target.accessible_name,
            step.target.associated_label,
            step.target.placeholder,
            step.target.test_id,
            step.target.semantic_context,
        ):
            if val:
                parts.append(val)
    return " ".join(p for p in parts if p)


def _build_candidate_text(cand: CandidateElement) -> str:
    parts = [
        cand.accessible_name,
        cand.visible_text,
        cand.associated_label,
        cand.placeholder,
        cand.test_id,
        cand.element_id,
        cand.name_attr,
    ]
    return " ".join(p for p in parts if p)


def score_candidates(
    step: WorkflowStep,
    candidates: list[CandidateElement],
) -> list[ScoredCandidate]:
    """Score extracted candidates using hard rejection rules plus 35/25/20/10/10 weights."""
    target_query = _build_target_query(step)
    target_context = (step.target.semantic_context if step.target else None) or step.intent
    expected_role = (step.target.role or "").lower() if step.target else ""
    expected_tag = (step.target.tag_name or "").lower() if step.target else ""

    scored: list[ScoredCandidate] = []
    for cand in candidates[:60]:
        compatible, reject_reason = is_action_compatible_with_candidate(step.type, cand)
        if not compatible:
            scored.append(
                ScoredCandidate(
                    candidate=cand,
                    total_score=0.0,
                    rejection_reason=reject_reason,
                )
            )
            continue

        cand_text = _build_candidate_text(cand)
        text_score, used_emb = _text_similarity(target_query, cand_text)

        cand_role = (cand.role or "").lower()
        cand_tag = cand.tag_name.lower()
        if expected_role and cand_role == expected_role:
            role_score = 1.0
        elif expected_tag and cand_tag == expected_tag:
            role_score = 0.8
        elif cand_role in ("button", "searchbox", "textbox", "combobox") and expected_role in (
            "button",
            "searchbox",
            "textbox",
            "combobox",
        ):
            role_score = 0.55
        else:
            role_score = 0.45 if not expected_role else 0.25

        cand_ctx = " ".join(
            p for p in (cand.nearby_heading, cand.surrounding_context) if p
        )
        context_score, _ = _text_similarity(target_context, cand_ctx)

        # Structural similarity: presence of semantic attributes + matching input type
        struct_hits = 0.0
        if cand.test_id:
            struct_hits += 0.35
        if cand.associated_label or cand.accessible_name:
            struct_hits += 0.35
        if cand.placeholder or cand.name_attr or cand.element_id:
            struct_hits += 0.3
        structure_score = min(1.0, struct_hits)

        # Gentle positional prior keeping controls in typical top/upper regions preferred when close
        position_score = max(0.2, 1.0 - min(0.8, cand.relative_y * 0.5))

        total = round(
            0.35 * text_score
            + 0.25 * role_score
            + 0.20 * context_score
            + 0.10 * structure_score
            + 0.10 * position_score,
            4,
        )

        scored.append(
            ScoredCandidate(
                candidate=cand,
                total_score=min(1.0, total),
                text_score=round(text_score, 4),
                role_score=round(role_score, 4),
                context_score=round(context_score, 4),
                structure_score=round(structure_score, 4),
                position_score=round(position_score, 4),
                used_embeddings=used_emb,
            )
        )

    scored.sort(key=lambda item: item.total_score, reverse=True)
    return scored


def select_unambiguous_semantic_match(
    scored: list[ScoredCandidate],
    *,
    min_score: float = 0.58,
    min_margin: float = 0.10,
) -> tuple[ScoredCandidate | None, str]:
    """Return top candidate only when threshold and separation from runner-up both hold."""
    eligible = [item for item in scored if item.rejection_reason is None]
    if not eligible:
        return None, "No compatible interactive candidates passed hard rejection rules."

    top = eligible[0]
    if top.total_score < min_score:
        return (
            None,
            f"Top candidate '{top.candidate.accessible_name or top.candidate.locator_value}' scored {top.total_score:.2f} (below {min_score:.2f} threshold).",
        )

    if len(eligible) > 1:
        second = eligible[1]
        margin = top.total_score - second.total_score
        if margin < min_margin:
            return (
                None,
                f"Ambiguous semantic candidates: top score {top.total_score:.2f} vs runner-up {second.total_score:.2f} (margin {margin:.2f} < {min_margin:.2f}).",
            )

    return (
        top,
        f"Semantic match '{top.candidate.accessible_name or top.candidate.locator_value}' ({top.candidate.locator_value}) scored {top.total_score:.2f}.",
    )
