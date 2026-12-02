from app.services.dedupe import is_duplicate, normalize_input


def test_normalize_collapses_whitespace():
    assert normalize_input("a  b\n\n") == "a b"


def test_duplicate_detection():
    seen: set[str] = set()
    assert is_duplicate("1 2", seen) is False
    assert is_duplicate("1  2", seen) is True