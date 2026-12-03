"""Wrap LangGraph node callables with optional Langfuse spans (SDK v5)."""

from __future__ import annotations

from typing import Callable

from ..observability.langfuse_tracing import node_span

NodeFn = Callable[[dict], dict]


def instrument_node(name: str, fn: NodeFn) -> NodeFn:
    def wrapped(state: dict) -> dict:
        with node_span(name, input_data={"node": name}):
            return fn(state)

    return wrapped