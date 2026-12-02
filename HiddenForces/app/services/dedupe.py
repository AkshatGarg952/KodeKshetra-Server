from __future__ import annotations

import hashlib
import re


def normalize_input(text: str) -> str:
    """Collapse whitespace for near-duplicate detection."""
    collapsed = re.sub(r"[ \t]+", " ", text.strip())
    collapsed = re.sub(r"\n+", "\n", collapsed)
    return collapsed


def input_fingerprint(text: str) -> str:
    return hashlib.sha256(normalize_input(text).encode("utf-8")).hexdigest()


def is_duplicate(text: str, seen: set[str]) -> bool:
    fp = input_fingerprint(text)
    if fp in seen:
        return True
    seen.add(fp)
    return False