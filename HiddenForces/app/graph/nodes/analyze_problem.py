from __future__ import annotations

import logging
import uuid

from ...schemas.graph_state import GraphState
from ...schemas.llm_outputs import AnalyzeProblemOutput
from ...schemas.problem_spec import ProblemSpec, ScalarBound
from ...services.llm import invoke_structured

logger = logging.getLogger(__name__)


def analyze_problem_node(state: dict) -> dict:
    gs = GraphState.model_validate(state)
    if not gs.request_id:
        gs.request_id = str(uuid.uuid4())

    meta = gs.metadata
    prompt = f"""
Analyze this competitive programming problem and return structured JSON.

Platform: {gs.platform}
Title: {meta.get("title", "")}
Description:
{meta.get("description", "")}

Input format:
{meta.get("inputFormat", "")}

Output format:
{meta.get("outputFormat", "")}

Examples (do not copy):
{meta.get("examples", [])}

Tags: {meta.get("tags", [])}

Extract:
- input/output grammar
- every numeric constraint as text AND scalar_bounds (name, min_value, max_value when known)
- which edge-case categories apply (minimal, boundary, special_structure, adversarial, random_small, stress_large)
- whether input is multi-test (single integer t on first line)
"""

    parsed, retries = invoke_structured(prompt, AnalyzeProblemOutput)
    bounds = []
    for raw in parsed.scalar_bounds:
        try:
            bounds.append(ScalarBound.model_validate(raw))
        except Exception:
            continue

    spec = ProblemSpec(
        title=meta.get("title", gs.problem_id),
        platform=gs.platform,
        summary=parsed.summary,
        input_grammar=parsed.input_grammar or meta.get("inputFormat", ""),
        output_grammar=parsed.output_grammar or meta.get("outputFormat", ""),
        scalar_bounds=bounds,
        edge_case_categories=parsed.edge_case_categories,
        raw_constraints=parsed.raw_constraints,
        multi_test=parsed.multi_test,
        notes=parsed.notes,
    )

    logger.info(
        "analyze_problem_complete",
        extra={"request_id": gs.request_id, "problem_id": gs.problem_id, "llm_retries": retries},
    )
    return GraphState(
        **{**gs.model_dump(), "problem_spec": spec, "llm_retry_count": gs.llm_retry_count + retries}
    ).model_dump()