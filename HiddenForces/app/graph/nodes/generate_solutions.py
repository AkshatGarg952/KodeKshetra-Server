from __future__ import annotations

import logging

from ...schemas.graph_state import GeneratedSolutions, GraphState
from ...schemas.llm_outputs import SolutionsOutput
from ...services.llm import invoke_structured

logger = logging.getLogger(__name__)


def generate_solutions_node(state: dict) -> dict:
    gs = GraphState.model_validate(state)
    spec = gs.problem_spec
    if spec is None:
        return {"status": "failed", "status_message": "missing problem_spec"}

    provided = gs.provided_solution or {}
    provided_code = provided.get("code", "")
    provided_lang = (provided.get("language") or "python").lower()

    provided_block = (
        f"Use this accepted solution as the reference (adapt if needed):\n{provided_code}"
        if provided_code
        else ""
    )
    prompt = f"""
Write two Python solutions for this problem (stdin/stdout, no extra debug output).

Problem summary: {spec.summary}
Input grammar: {spec.input_grammar}
Output grammar: {spec.output_grammar}
Constraints: {spec.raw_constraints}

1) reference_code — optimal or standard correct solution.
2) brute_force_code — obviously correct but slow; fine to use enumeration for small inputs.

{provided_block}

Return only complete runnable Python for each.
"""

    parsed, retries = invoke_structured(prompt, SolutionsOutput)
    reference = provided_code.strip() or parsed.reference_code.strip()
    solutions = GeneratedSolutions(
        reference_code=reference,
        brute_force_code=parsed.brute_force_code.strip(),
        language=provided_lang if provided_code else "python",
    )

    logger.info(
        "generate_solutions_complete",
        extra={"request_id": gs.request_id, "has_provided": bool(provided_code)},
    )
    return GraphState(
        **{
            **gs.model_dump(),
            "solutions": solutions,
            "llm_retry_count": gs.llm_retry_count + retries,
        }
    ).model_dump()