"""
Execute Python solutions via the existing Code-Runner /execute endpoint (Judge0-backed).
"""

from __future__ import annotations

import logging
from typing import List, Optional

import httpx

from ..config import get_settings

logger = logging.getLogger(__name__)


async def run_on_inputs(
    code: str,
    inputs: List[str],
    *,
    language: str = "python",
    time_limit: float = 2,
    memory_limit: int = 256_000,
    timeout: float = 120,
) -> List[Optional[str]]:
    """
    Returns stdout per input, or None on execution error.
    """
    if not inputs:
        return []

    settings = get_settings()
    headers = {}
    if settings.internal_service_token:
        headers["x-internal-token"] = settings.internal_service_token

    payload = {
        "code": code,
        "language": language,
        "inputs": inputs,
        "timeLimit": time_limit,
        "memoryLimit": memory_limit,
    }

    url = f"{settings.code_runner_url}/execute"
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

    outputs = data.get("outputs") or []
    results: List[Optional[str]] = []
    for item in outputs:
        if isinstance(item, str) and item.startswith("Error:"):
            results.append(None)
        else:
            results.append(str(item) if item is not None else None)
    return results


def run_on_inputs_sync(
    code: str,
    inputs: List[str],
    *,
    language: str = "python",
    time_limit: float = 2,
    memory_limit: int = 256_000,
    timeout: float = 120,
) -> List[Optional[str]]:
    """Sync wrapper — LangGraph nodes use workflow.invoke (no event loop)."""
    if not inputs:
        return []

    settings = get_settings()
    headers = {}
    if settings.internal_service_token:
        headers["x-internal-token"] = settings.internal_service_token

    payload = {
        "code": code,
        "language": language,
        "inputs": inputs,
        "timeLimit": time_limit,
        "memoryLimit": memory_limit,
    }
    url = f"{settings.code_runner_url}/execute"

    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()

    outputs = data.get("outputs") or []
    results: List[Optional[str]] = []
    for item in outputs:
        if isinstance(item, str) and item.startswith("Error:"):
            results.append(None)
        else:
            results.append(str(item) if item is not None else None)
    return results