from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from .problem_spec import ProblemSpec
from .test_case import CandidateTestCase, VerifiedTestCase


class GeneratedSolutions(BaseModel):
    reference_code: str = ""
    brute_force_code: str = ""
    language: str = "python"


class CoverageReport(BaseModel):
    missing_categories: List[str] = Field(default_factory=list)
    missing_boundaries: List[str] = Field(default_factory=list)
    score: float = 0.0
    feedback: str = ""


class VerificationStats(BaseModel):
    total_candidates: int = 0
    constraint_rejected: int = 0
    duplicate_rejected: int = 0
    execution_rejected: int = 0
    disagreement_count: int = 0
    valid_count: int = 0


class GraphState(BaseModel):
    """Full agent state; LangGraph nodes return partial dict updates."""

    request_id: str = ""
    problem_id: str = ""
    platform: str = "codeforces"
    metadata: Dict[str, Any] = Field(default_factory=dict)
    provided_solution: Optional[Dict[str, Any]] = None

    problem_spec: Optional[ProblemSpec] = None
    solutions: Optional[GeneratedSolutions] = None

    candidate_tests: List[CandidateTestCase] = Field(default_factory=list)
    verified_tests: List[VerifiedTestCase] = Field(default_factory=list)
    coverage: Optional[CoverageReport] = None
    verification_stats: VerificationStats = Field(default_factory=VerificationStats)

    critique_iteration: int = 0
    llm_retry_count: int = 0
    solution_regeneration_attempted: bool = False

    status: Literal[
        "running",
        "partial",
        "completed",
        "failed",
    ] = "running"
    status_message: str = ""
    hidden_test_cases: List[str] = Field(default_factory=list)

    def merge_update(self, **kwargs: Any) -> Dict[str, Any]:
        """Return a dict safe to merge into LangGraph state."""
        merged = self.model_copy(update=kwargs)
        return merged.model_dump()