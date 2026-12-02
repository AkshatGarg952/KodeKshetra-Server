from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from .problem_spec import TestCategory


class CandidateTestCase(BaseModel):
    category: TestCategory
    input_text: str
    rationale: str = ""
    generator_script: Optional[str] = None


class VerifiedTestCase(BaseModel):
    category: TestCategory
    input_text: str
    expected_output: str
    rationale: str = ""