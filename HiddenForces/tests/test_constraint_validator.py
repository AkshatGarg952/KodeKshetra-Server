from app.schemas.problem_spec import ProblemSpec, ScalarBound
from app.services.constraint_validator import validate_input_against_spec


def test_rejects_empty_input():
    spec = ProblemSpec(title="t", platform="codeforces", scalar_bounds=[ScalarBound(name="n", min_value=1)])
    assert validate_input_against_spec("", spec)[0] is False


def test_rejects_out_of_bounds():
    spec = ProblemSpec(
        title="t",
        platform="codeforces",
        scalar_bounds=[ScalarBound(name="n", min_value=1, max_value=10)],
    )
    ok, _ = validate_input_against_spec("100", spec)
    assert ok is False


def test_accepts_in_bounds():
    spec = ProblemSpec(
        title="t",
        platform="codeforces",
        scalar_bounds=[ScalarBound(name="n", min_value=1, max_value=100)],
    )
    ok, _ = validate_input_against_spec("5", spec)
    assert ok is True