from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from .problem_spec import TestCategory


class AnalyzeProblemOutput(BaseModel):
    summary: str
    input_grammar: str
    output_grammar: str
    raw_constraints: List[str] = Field(default_factory=list)
    scalar_bounds: List[dict] = Field(default_factory=list)
    edge_case_categories: List[TestCategory] = Field(default_factory=list)
    multi_test: bool = False
    notes: str = ""


class SolutionsOutput(BaseModel):
    reference_code: str
    brute_force_code: str


class GeneratedTestBundle(BaseModel):
    category: TestCategory
    input_text: str = ""
    rationale: str = ""
    generator_script: Optional[str] = None


class GenerateTestsOutput(BaseModel):
    tests: List[GeneratedTestBundle] = Field(default_factory=list)


class CritiqueOutput(BaseModel):
    missing_categories: List[str] = Field(default_factory=list)
    missing_boundaries: List[str] = Field(default_factory=list)
    coverage_score: float = Field(ge=0, le=1)
    feedback: str = ""
    needs_more_tests: bool = False