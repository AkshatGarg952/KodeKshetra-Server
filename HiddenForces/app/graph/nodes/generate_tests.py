from __future__ import annotations

import logging

from ...config import get_settings
from ...schemas.graph_state import GraphState
from ...schemas.llm_outputs import GenerateTestsOutput
from ...schemas.test_case import CandidateTestCase
from ...services.llm import invoke_structured
from ...services.stress_generator import run_generator_script

logger = logging.getLogger(__name__)

ALL_CATEGORIES = [
    "minimal",
    "boundary",
    "special_structure",
    "adversarial",
    "random_small",
    "stress_large",
]


def generate_tests_node(state: dict) -> dict:
    gs = GraphState.model_validate(state)
    settings = get_settings()
    spec = gs.problem_spec
    if spec is None:
        return {"status": "failed", "status_message": "missing problem_spec"}

    feedback = ""
    if gs.coverage and gs.coverage.feedback:
        feedback = f"\nPrior coverage feedback (address these gaps):\n{gs.coverage.feedback}\n"

    prompt = f"""
Generate hidden test INPUTS for this problem. Platform: {spec.platform}

Summary: {spec.summary}
Input grammar: {spec.input_grammar}
Constraints: {spec.raw_constraints}
Scalar bounds: {[b.model_dump() for b in spec.scalar_bounds]}

Categories to cover: {spec.edge_case_categories or ALL_CATEGORIES}
Produce up to {settings.max_candidate_tests} tests total, at most {settings.max_tests_per_category} per category.
Do NOT copy sample examples: {gs.metadata.get("examples", [])}
{feedback}

For stress_large: prefer generator_script — short Python using only random/math/print, no imports beyond random and math.
For other categories: set input_text directly.

Each test: category, input_text OR generator_script, rationale.
"""

    parsed, retries = invoke_structured(prompt, GenerateTestsOutput)
    candidates: list[CandidateTestCase] = list(gs.candidate_tests)

    for item in parsed.tests:
        input_text = item.input_text.strip()
        if not input_text and item.generator_script:
            generated = run_generator_script(item.generator_script)
            if generated:
                input_text = generated

        if not input_text:
            continue

        candidates.append(
            CandidateTestCase(
                category=item.category,
                input_text=input_text,
                rationale=item.rationale,
                generator_script=item.generator_script,
            )
        )

    # Cap list size
    candidates = candidates[: settings.max_candidate_tests]

    logger.info(
        "generate_tests_complete",
        extra={"request_id": gs.request_id, "candidate_count": len(candidates)},
    )
    return GraphState(
        **{
            **gs.model_dump(),
            "candidate_tests": candidates,
            "llm_retry_count": gs.llm_retry_count + retries,
        }
    ).model_dump()