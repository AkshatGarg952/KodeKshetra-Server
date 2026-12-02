"""
Backward-compatible entry — the agent graph lives in app.graph.build.
"""

from .graph.build import build_agent_graph

__all__ = ["build_workflow"]


def build_workflow():
    return build_agent_graph()