from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional

from .config import get_settings
from .graph.build import build_agent_graph
from .observability.langfuse_tracing import request_trace
from .observability.request_context import request_id_var
from .schemas.graph_state import GraphState

logger = logging.getLogger(__name__)
_compiled_graph = None


def build_generation_metadata(problem, platform: str) -> dict:
    metadata = problem.model_dump()
    metadata["examples"] = metadata.get("examples") or metadata.get("sampleTests") or []
    metadata["inputFormat"] = metadata.get("inputFormat") or ""
    metadata["outputFormat"] = metadata.get("outputFormat") or ""
    metadata["rating"] = metadata.get("rating") or 0
    metadata["platform"] = platform
    return metadata


def _get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_agent_graph()
    return _compiled_graph


def generate_hidden_test_cases(problem, platform: str, solution=None) -> List[str]:
    settings = get_settings()
    metadata = build_generation_metadata(problem, platform)
    request_id = str(uuid.uuid4())

    initial = GraphState(
        request_id=request_id,
        problem_id=metadata.get("problemId", "unknown"),
        platform=platform,
        metadata=metadata,
        provided_solution=solution.model_dump() if solution else None,
    ).model_dump()

    trace_metadata = {
        "problem_id": metadata.get("problemId"),
        "platform": platform,
        "graph_version": settings.graph_version,
        "model": settings.gemini_model,
    }

    token = request_id_var.set(request_id)
    try:
        with request_trace(request_id=request_id, name="hidden_test_generation", metadata=trace_metadata):
            try:
                result = _get_graph().invoke(initial)
            except Exception as exc:
                logger.exception(
                    "graph_execution_failed",
                    extra={"request_id": request_id, "problem_id": metadata.get("problemId")},
                )
                raise exc
    finally:
        request_id_var.reset(token)

    gs = GraphState.model_validate(result)
    logger.info(
        "generation_finished",
        extra={
            "request_id": request_id,
            "problem_id": gs.problem_id,
            "status": gs.status,
            "count": len(gs.hidden_test_cases),
            "iterations": gs.critique_iteration,
        },
    )

    if gs.hidden_test_cases:
        return gs.hidden_test_cases

    if gs.status == "partial":
        return [c.input_text for c in gs.candidate_tests if c.input_text][:10]

    return []


def generate_hidden_test_cases_verbose(
    problem, platform: str, solution=None
) -> Dict[str, Any]:
    """Internal/eval entry — includes full graph state metadata."""
    settings = get_settings()
    metadata = build_generation_metadata(problem, platform)
    request_id = str(uuid.uuid4())
    initial = GraphState(
        request_id=request_id,
        problem_id=metadata.get("problemId", "unknown"),
        platform=platform,
        metadata=metadata,
        provided_solution=solution.model_dump() if solution else None,
    ).model_dump()

    trace_metadata = {
        "problem_id": metadata.get("problemId"),
        "platform": platform,
        "graph_version": settings.graph_version,
        "model": settings.gemini_model,
        "source": "evals.run",
    }

    token = request_id_var.set(request_id)
    try:
        with request_trace(request_id=request_id, name="hidden_test_generation", metadata=trace_metadata):
            result = _get_graph().invoke(initial)
    finally:
        request_id_var.reset(token)
    return GraphState.model_validate(result).model_dump()