"""
Deterministic constraint checks derived from ProblemSpec — not LLM-based.
"""

from __future__ import annotations

import re
from typing import Iterable, List, Optional

from ..schemas.problem_spec import ProblemSpec, ScalarBound


_INTEGER_PATTERN = re.compile(r"-?\d+")


def _extract_ints(text: str) -> List[int]:
    return [int(match) for match in _INTEGER_PATTERN.findall(text)]


def _bound_for_name(bounds: Iterable[ScalarBound], name: str) -> Optional[ScalarBound]:
    lowered = name.lower()
    for bound in bounds:
        if bound.name.lower() == lowered:
            return bound
    return None


def _check_scalar_bounds(spec: ProblemSpec, values: List[int]) -> tuple[bool, str]:
    """
    Heuristic: map first scalar bound with min/max to all values if only one bound defined.
    For multiple bounds, check global min/max envelope from spec.
    """
    active = [b for b in spec.scalar_bounds if b.min_value is not None or b.max_value is not None]
    if not active:
        # Parse raw constraint lines like "1 <= n <= 10^5"
        for line in spec.raw_constraints:
            for span in re.findall(
                r"(\d+)\s*≤|<=?\s*(\w+)\s*≤|<=?\s*(\d+(?:\^?\d+)?)",
                line.replace("^", "**"),
            ):
                pass
        return True, ""

    global_min = min((b.min_value for b in active if b.min_value is not None), default=None)
    global_max = max((b.max_value for b in active if b.max_value is not None), default=None)

    for value in values:
        if global_min is not None and value < global_min:
            return False, f"value {value} below minimum {global_min}"
        if global_max is not None and value > global_max:
            return False, f"value {value} above maximum {global_max}"
    return True, ""


def validate_input_against_spec(input_text: str, spec: ProblemSpec) -> tuple[bool, str]:
    """
    Validate a single test input string. Returns (ok, reason).
    """
    if not input_text or not input_text.strip():
        return False, "empty input"

    values = _extract_ints(input_text)
    if not values and spec.scalar_bounds:
        # Some string problems have no integers; allow if grammar suggests strings only.
        if "string" in spec.input_grammar.lower() and spec.input_grammar.strip():
            return True, ""

    ok, reason = _check_scalar_bounds(spec, values)
    if not ok:
        return False, reason

    if spec.multi_test:
        lines = [line for line in input_text.strip().splitlines() if line.strip()]
        if lines:
            try:
                t = int(lines[0].strip())
                if t < 1:
                    return False, "multi-test count t must be >= 1"
            except ValueError:
                return False, "first line must be test count t for multi-test format"

    return True, ""