"""Wrap LangGraph node callables with optional Langfuse spans."""

from __future__ import annotations

from typing import Callable

from ..observability.langfuse_tracing import get_langfuse
from ..schemas.graph_state import GraphState

NodeFn = Callable[[dict], dict]


def instrument_node(name: str, fn: NodeFn) -> NodeFn:
    def wrapped(state: dict) -> dict:
        gs = GraphState.model_validate(state)
        lf = get_langfuse()
        span = None
        if lf and gs.request_id:
            trace = lf.trace(id=gs.request_id)
            span = trace.span(name=name)
        try:
            return fn(state)
        finally:
            if span is not None:
                try:
                    span.end()
                except Exception:
                    pass

    return wrapped