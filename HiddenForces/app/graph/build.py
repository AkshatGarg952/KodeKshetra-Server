"""Compile the agentic test-generation LangGraph."""

from __future__ import annotations

from langgraph.graph import END, StateGraph

from .instrumentation import instrument_node
from .nodes.analyze_problem import analyze_problem_node
from .nodes.critique_coverage import critique_coverage_node, route_after_critique
from .nodes.finalize import finalize_node
from .nodes.generate_solutions import generate_solutions_node
from .nodes.generate_tests import generate_tests_node
from .nodes.verify_tests import verify_tests_node


def build_agent_graph():
    graph = StateGraph(dict)
    graph.add_node("analyze_problem", instrument_node("analyze_problem", analyze_problem_node))
    graph.add_node("generate_solutions", instrument_node("generate_solutions", generate_solutions_node))
    graph.add_node("generate_tests", instrument_node("generate_tests", generate_tests_node))
    graph.add_node("critique_coverage", instrument_node("critique_coverage", critique_coverage_node))
    graph.add_node("verify_tests", instrument_node("verify_tests", verify_tests_node))
    graph.add_node("finalize", instrument_node("finalize", finalize_node))

    graph.set_entry_point("analyze_problem")
    graph.add_edge("analyze_problem", "generate_solutions")
    graph.add_edge("generate_solutions", "generate_tests")
    graph.add_edge("generate_tests", "critique_coverage")
    graph.add_conditional_edges(
        "critique_coverage",
        route_after_critique,
        {
            "generate_tests": "generate_tests",
            "verify_tests": "verify_tests",
            "finalize": "finalize",
        },
    )
    graph.add_edge("verify_tests", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()