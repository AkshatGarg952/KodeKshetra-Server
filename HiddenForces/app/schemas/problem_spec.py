from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class TestCategory(str, Enum):
    MINIMAL = "minimal"
    BOUNDARY = "boundary"
    SPECIAL_STRUCTURE = "special_structure"
    ADVERSARIAL = "adversarial"
    RANDOM_SMALL = "random_small"
    STRESS_LARGE = "stress_large"


class ScalarBound(BaseModel):
    """Named scalar or size variable with optional numeric bounds."""

    name: str
    description: str = ""
    min_value: Optional[int] = None
    max_value: Optional[int] = None


class ProblemSpec(BaseModel):
    """Structured problem understanding produced by analyze_problem."""

    title: str
    platform: str
    summary: str = ""
    input_grammar: str = ""
    output_grammar: str = ""
    scalar_bounds: List[ScalarBound] = Field(default_factory=list)
    edge_case_categories: List[TestCategory] = Field(default_factory=list)
    # Free-text constraints for heuristic parsing in the deterministic validator.
    raw_constraints: List[str] = Field(default_factory=list)
    multi_test: bool = False
    notes: str = ""