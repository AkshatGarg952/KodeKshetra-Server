"""Optional Langfuse tracing — disabled unless LANGFUSE_ENABLED=true."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Dict, Generator, Optional

from ..config import get_settings

logger = logging.getLogger(__name__)

_langfuse_client = None


def get_langfuse():
    global _langfuse_client
    settings = get_settings()
    if not settings.langfuse_enabled:
        return None
    if _langfuse_client is None:
        try:
            from langfuse import Langfuse

            _langfuse_client = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                host=settings.langfuse_host,
            )
        except Exception as exc:
            logger.warning("langfuse_init_failed", extra={"error": str(exc)})
            return None
    return _langfuse_client


@contextmanager
def request_trace(
    *,
    request_id: str,
    name: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Generator[Any, None, None]:
    lf = get_langfuse()
    if lf is None:
        yield None
        return

    trace = lf.trace(id=request_id, name=name, metadata=metadata or {})
    try:
        yield trace
    finally:
        try:
            lf.flush()
        except Exception:
            pass


@contextmanager
def node_span(trace: Any, name: str, input_data: Optional[Dict[str, Any]] = None):
    if trace is None:
        yield None
        return
    span = trace.span(name=name, input=input_data or {})
    try:
        yield span
    finally:
        try:
            span.end()
        except Exception:
            pass


def score_trace(request_id: str, name: str, value: float, comment: str = "") -> None:
    lf = get_langfuse()
    if lf is None:
        return
    try:
        lf.score(trace_id=request_id, name=name, value=value, comment=comment)
    except Exception as exc:
        logger.debug("langfuse_score_failed", extra={"error": str(exc)})