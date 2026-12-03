"""
Shared Gemini access with structured Pydantic output and repair retries.
"""

from __future__ import annotations

import json
import logging
from contextlib import nullcontext
from typing import Type, TypeVar

from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, ValidationError

from ..config import get_settings
from ..observability.langfuse_tracing import get_langfuse
from ..observability.request_context import langfuse_trace_id_var

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def get_llm() -> ChatGoogleGenerativeAI:
    settings = get_settings()
    api_key = (settings.google_api_key or "").strip()
    if not api_key:
        raise RuntimeError(
            "Missing GOOGLE_API_KEY. Set it in HiddenForces/.env or export GOOGLE_API_KEY "
            "before running evals or the API."
        )
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=api_key,
        timeout=settings.gemini_timeout_seconds,
    )


def invoke_structured(
    prompt: str,
    schema: Type[T],
    *,
    max_retries: int | None = None,
    repair_instruction: str | None = None,
) -> tuple[T, int]:
    """
    Call the LLM and parse into `schema`. Returns (parsed, retry_count).
    One repair path beats brittle json.loads fallbacks in every node.
    """
    settings = get_settings()
    retries = max_retries if max_retries is not None else settings.max_llm_retries
    llm = get_llm()

    structured = llm.with_structured_output(schema, method="json_schema")
    last_error: Exception | None = None
    current_prompt = prompt

    for attempt in range(retries + 1):
        try:
            lf = get_langfuse()
            trace_id = langfuse_trace_id_var.get()
            gen_ctx = nullcontext()
            if lf and trace_id:
                trace_context = {"trace_id": trace_id}
                gen_ctx = lf.start_as_current_observation(
                    as_type="generation",
                    name=f"structured:{schema.__name__}",
                    model=settings.gemini_model,
                    input=current_prompt[:8000],
                    trace_context=trace_context,
                )

            with gen_ctx as generation:
                result = structured.invoke(current_prompt)
                if generation is not None:
                    try:
                        out = result if isinstance(result, dict) else getattr(result, "model_dump", lambda: result)()
                        generation.update(output=out)
                    except Exception:
                        pass
            if isinstance(result, schema):
                return result, attempt
            if isinstance(result, dict):
                return schema.model_validate(result), attempt
            raise TypeError(f"Unexpected structured result type: {type(result)}")
        except (ValidationError, json.JSONDecodeError, TypeError, ValueError) as exc:
            last_error = exc
            logger.warning("structured_output_failed", extra={"attempt": attempt, "error": str(exc)})
            if attempt >= retries:
                break
            fix = repair_instruction or (
                "Your previous response did not match the required JSON schema. "
                f"Validation error: {exc}. Return ONLY valid JSON for the schema."
            )
            current_prompt = f"{prompt}\n\n---\nREPAIR:\n{fix}"

    assert last_error is not None
    raise last_error