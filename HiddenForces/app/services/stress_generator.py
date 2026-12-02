"""Run small LLM-authored generator scripts locally (stress inputs, not token-by-token)."""

from __future__ import annotations

import subprocess
import sys
import textwrap
from typing import Optional


def run_generator_script(script: str, timeout_seconds: float = 5.0) -> Optional[str]:
    """
    Execute a tiny Python script that must print the test input to stdout.
    WHY: large tests via code, not LLM tokens.
    """
    wrapped = textwrap.dedent(script).strip()
    if not wrapped:
        return None

    forbidden = ("import os", "import subprocess", "open(", "__import__", "socket", "requests")
    lowered = wrapped.lower()
    if any(token in lowered for token in forbidden):
        return None

    try:
        completed = subprocess.run(
            [sys.executable, "-c", wrapped],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None

    if completed.returncode != 0:
        return None
    stdout = (completed.stdout or "").strip()
    return stdout if stdout else None