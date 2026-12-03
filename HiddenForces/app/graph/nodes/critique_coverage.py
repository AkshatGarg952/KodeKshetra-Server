from __future__ import annotations

import logging

from ...config import get_settings
from ...schemas.graph_state import CoverageReport, GraphState
from ...schemas.llm_outputs import CritiqueOutput
from ...services.llm import invoke_structured

logger = logging.getLogger(__name__)

REQUIRED_CATEGORIES = {"minimal", "boundary", "special_structure"}


def _deterministic_coverage(gs: GraphState) -> CoverageReport:
    """Free-tier friendly: no extra LLM call for coverage critique."""
    categories_present = {c.category.value for c in gs.candidate_tests}
    missing = sorted(REQUIRED_CATEGORIES - categories_present)
    score = (len(REQUIRED_CATEGORIES) - len(missing)) / len(REQUIRED_CATEGORIES)
    feedback = ""
    if missing:
        feedback = f"Lite mode: add tests for {', '.join(missing)} (deterministic check only)."
    return CoverageReport(
        missing_categories=missing,
        missing_boundaries=[],
        score=round(score, 2),
        feedback=feedback,
    )


def critique_coverage_node(state: dict) -> dict:
    gs = GraphState.model_validate(state)
    settings = get_settings()

    if settings.graph_lite_mode:
        coverage = _deterministic_coverage(gs)
        iteration = gs.critique_iteration + 1
        logger.info(
            "critique_coverage_lite",
            extra={
                "request_id": gs.request_id,
                "coverage_score": coverage.score,
                "iteration": iteration,
            },
        )
        return GraphState(
            **{
                **gs.model_dump(),
                "coverage": coverage,
                "critique_iteration": iteration,
            }
        ).model_dump()

    categories_present = {c.category.value for c in gs.candidate_tests}
    prompt = f"""
Review test suite coverage for this problem.

Required categories for competitive problems: {sorted(REQUIRED_CATEGORIES)}
Problem edge categories: {[c.value for c in (gs.problem_spec.edge_case_categories if gs.problem_spec else [])]}

Present test categories: {sorted(categories_present)}
Test rationales:
{[c.model_dump() for c in gs.candidate_tests[:30]]}

Scalar bounds: {[b.model_dump() for b in (gs.problem_spec.scalar_bounds if gs.problem_spec else [])]}

Return coverage_score 0-1, missing_categories, missing_boundaries, feedback, needs_more_tests.
"""

    parsed, retries = invoke_structured(prompt, CritiqueOutput)
    coverage = CoverageReport(
        missing_categories=parsed.missing_categories,
        missing_boundaries=parsed.missing_boundaries,
        score=parsed.coverage_score,
        feedback=parsed.feedback,
    )

    iteration = gs.critique_iteration + 1

    logger.info(
        "critique_coverage_complete",
        extra={
            "request_id": gs.request_id,
            "coverage_score": coverage.score,
            "iteration": iteration,
        },
    )
    return GraphState(
        **{
            **gs.model_dump(),
            "coverage": coverage,
            "critique_iteration": iteration,
            "llm_retry_count": gs.llm_retry_count + retries,
        }
    ).model_dump()


def route_after_critique(state: dict) -> str:
    gs = GraphState.model_validate(state)
    settings = get_settings()

    if gs.status in ("failed", "partial"):
        return "finalize"

    if settings.graph_lite_mode:
        return "verify_tests"

    if gs.coverage and gs.coverage.score < 0.85 and gs.critique_iteration < settings.max_graph_iterations:
        if gs.coverage.missing_categories or gs.coverage.feedback:
            return "generate_tests"

    return "verify_tests"