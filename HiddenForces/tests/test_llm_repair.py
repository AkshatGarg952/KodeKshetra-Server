from unittest.mock import MagicMock, patch

import pytest
from pydantic import BaseModel

from app.services.llm import invoke_structured


class Tiny(BaseModel):
    value: int


@patch("app.services.llm.get_llm")
def test_invoke_structured_retries_on_bad_payload(mock_get_llm):
    llm = MagicMock()
    mock_get_llm.return_value = llm
    structured = MagicMock()
    llm.with_structured_output.return_value = structured
    structured.invoke.side_effect = [ValueError("bad"), Tiny(value=1)]

    result, retries = invoke_structured("prompt", Tiny, max_retries=1)
    assert result.value == 1
    assert retries == 1