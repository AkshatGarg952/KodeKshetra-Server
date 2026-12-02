from unittest.mock import patch

from app.graph.nodes.verify_tests import verify_tests_node
from app.schemas.graph_state import GeneratedSolutions, GraphState
from app.schemas.problem_spec import ProblemSpec, ScalarBound
from app.schemas.test_case import CandidateTestCase
from app.schemas.problem_spec import TestCategory as Cat


def _base_state():
    return GraphState(
        request_id="test",
        problem_id="p1",
        problem_spec=ProblemSpec(
            title="Sum",
            platform="codeforces",
            scalar_bounds=[ScalarBound(name="n", min_value=1, max_value=10**9)],
        ),
        solutions=GeneratedSolutions(
            reference_code="import sys\nprint(sum(map(int,sys.stdin.read().split())))",
            brute_force_code="import sys\nprint(sum(map(int,sys.stdin.read().split())))",
            language="python",
        ),
        candidate_tests=[
            CandidateTestCase(category=Cat.MINIMAL, input_text="1 2", rationale="min"),
        ],
        metadata={"timeLimit": 2, "memoryLimit": 256000},
    ).model_dump()


@patch("app.graph.nodes.verify_tests.run_on_inputs_sync", side_effect=TimeoutError("judge0"))
def test_judge0_timeout_partial(_mock):
    out = verify_tests_node(_base_state())
    assert out["verification_stats"]["execution_rejected"] >= 1


@patch("app.graph.nodes.verify_tests.run_on_inputs_sync")
def test_solution_disagreement(mock_run):
    mock_run.side_effect = [
        ["3"],
        ["4"],
    ]
    out = verify_tests_node(_base_state())
    assert out["verification_stats"]["disagreement_count"] == 1
    assert out["verified_tests"] == []