from app.graph.nodes.critique_coverage import route_after_critique
from app.schemas.graph_state import CoverageReport, GraphState


def test_routes_to_verify_when_coverage_sufficient():
    state = GraphState(
        coverage=CoverageReport(score=0.9, missing_categories=[], feedback=""),
        critique_iteration=1,
    ).model_dump()
    assert route_after_critique(state) == "verify_tests"


def test_routes_back_to_generate_on_gap():
    state = GraphState(
        coverage=CoverageReport(score=0.5, missing_categories=["boundary"], feedback="add n=1"),
        critique_iteration=1,
    ).model_dump()
    assert route_after_critique(state) == "generate_tests"