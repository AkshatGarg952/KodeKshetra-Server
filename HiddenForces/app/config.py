"""
Central configuration from environment. No secrets in code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

_dotenv_loaded = False


def _load_dotenv_once() -> None:
    """CLI paths (e.g. python -m evals.run) do not import app.main; load .env here."""
    global _dotenv_loaded
    if _dotenv_loaded:
        return
    try:
        from dotenv import load_dotenv

        root = Path(__file__).resolve().parent.parent
        load_dotenv(root / ".env")
    except ImportError:
        pass
    _dotenv_loaded = True


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    google_api_key: str
    gemini_model: str
    gemini_timeout_seconds: float

    code_runner_url: str
    internal_service_token: str | None

    max_graph_iterations: int
    max_llm_retries: int
    max_candidate_tests: int
    max_tests_per_category: int
    request_timeout_seconds: float
    brute_force_max_input_size: int

    langfuse_enabled: bool
    langfuse_public_key: str | None
    langfuse_secret_key: str | None
    langfuse_host: str

    graph_version: str
    log_json: bool
    graph_lite_mode: bool


def clear_settings_cache() -> None:
    get_settings.cache_clear()


@lru_cache
def get_settings() -> Settings:
    _load_dotenv_once()
    lite = _env_bool("GRAPH_LITE_MODE", False)
    return Settings(
        google_api_key=os.getenv("GOOGLE_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite"),
        gemini_timeout_seconds=_env_float("GEMINI_TIMEOUT_SECONDS", 60.0),
        code_runner_url=os.getenv("CODE_RUNNER_URL", "http://127.0.0.1:9000").rstrip("/"),
        internal_service_token=os.getenv("INTERNAL_SERVICE_TOKEN") or None,
        max_graph_iterations=_env_int("MAX_GRAPH_ITERATIONS", 1 if lite else 3),
        max_llm_retries=_env_int("MAX_LLM_RETRIES", 1 if lite else 2),
        max_candidate_tests=_env_int("MAX_CANDIDATE_TESTS", 12 if lite else 24),
        max_tests_per_category=_env_int("MAX_TESTS_PER_CATEGORY", 2 if lite else 4),
        request_timeout_seconds=_env_float("REQUEST_TIMEOUT_SECONDS", 280.0),
        brute_force_max_input_size=_env_int("BRUTE_FORCE_MAX_INPUT_SIZE", 8000),
        langfuse_enabled=_env_bool("LANGFUSE_ENABLED", False),
        langfuse_public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
        langfuse_secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
        langfuse_host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
        graph_version=os.getenv("GRAPH_VERSION", "v2-agentic-lite" if lite else "v2-agentic"),
        log_json=_env_bool("LOG_JSON", True),
        graph_lite_mode=lite,
    )