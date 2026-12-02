from __future__ import annotations

import logging

from ...config import get_settings
from ...observability.langfuse_tracing import get_langfuse, score_trace
from ...schemas.graph_state import GraphState

logger = logging.getLogger(__name__)


def finalize_node(state: dict) -> dict:
    gs = GraphState.model_validate(state)
    hidden = [v.input_text for v in gs.verified_tests]

    # Fall back to constraint-valid candidates if execution unavailable (partial)
    if not hidden and gs.status == "partial":
        hidden = [c.input_text for c in gs.candidate_tests[:10]]

    stats = gs.verification_stats
    total = max(stats.total_candidates, 1)
    valid_ratio = stats.valid_count / total
    agreement_denom = max(stats.valid_count + stats.disagreement_count, 1)
    agreement = 1.0 - (stats.disagreement_count / agreement_denom)
    coverage_score = gs.coverage.score if gs.coverage else 0.0

    final_status = gs.status if hidden else "failed"
    if hidden and final_status == "failed":
        final_status = "partial"

    settings = get_settings()
    lf = get_langfuse()
    if lf:
        try:
            lf.trace(
                id=gs.request_id,
                metadata={
                    "problem_id": gs.problem_id,
                    "model": settings.gemini_model,
                    "graph_version": settings.graph_version,
                    "iteration_count": gs.critique_iteration,
                    "final_status": final_status,
                },
            )
        except Exception:
            pass

    score_trace(gs.request_id, "valid_test_ratio", valid_ratio)
    score_trace(gs.request_id, "solution_agreement", agreement)
    score_trace(gs.request_id, "coverage_score", coverage_score)

    logger.info(
        "finalize_complete",
        extra={
            "request_id": gs.request_id,
            "problem_id": gs.problem_id,
            "count": len(hidden),
            "status": final_status,
        },
    )
    return GraphState(
        **{**gs.model_dump(), "hidden_test_cases": hidden, "status": final_status}
    ).model_dump()