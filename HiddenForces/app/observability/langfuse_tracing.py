"""Optional Langfuse tracing (SDK v5+) — disabled unless LANGFUSE_ENABLED=true."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Dict, Generator, Optional

from ..config import get_settings
from .request_context import langfuse_trace_id_var

logger = logging.getLogger(__name__)

_langfuse_client = None


def get_langfuse():
    global _langfuse_client
    settings = get_settings()
    if not settings.langfuse_enabled:
        return None
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        logger.warning("langfuse_enabled_but_keys_missing")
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


def flush_langfuse() -> None:
    lf = get_langfuse()
    if lf is None:
        return
    try:
        lf.flush()
    except Exception as exc:
        logger.warning("langfuse_flush_failed", extra={"error": str(exc)})


def resolve_trace_id(lf: Any, request_id: str) -> str:
    """Stable Langfuse trace id for a given logical request id."""
    if hasattr(lf, "create_trace_id"):
        return lf.create_trace_id(seed=request_id)
    return request_id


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

    trace_id = resolve_trace_id(lf, request_id)
    token = langfuse_trace_id_var.set(trace_id)
    trace_context = {"trace_id": trace_id}

    try:
        with lf.start_as_current_observation(
            as_type="span",
            name=name,
            input=metadata or {},
            trace_context=trace_context,
        ) as root:
            try:
                yield root
            finally:
                try:
                    root.update(
                        metadata={
                            **(metadata or {}),
                            "request_id": request_id,
                            "langfuse_trace_id": trace_id,
                        }
                    )
                except Exception:
                    pass
    finally:
        langfuse_trace_id_var.reset(token)
        flush_langfuse()


@contextmanager
def node_span(name: str, input_data: Optional[Dict[str, Any]] = None):
    """Nested span under the active request trace (SDK v5)."""
    lf = get_langfuse()
    if lf is None:
        yield None
        return

    trace_id = langfuse_trace_id_var.get()
    trace_context = {"trace_id": trace_id} if trace_id else None

    kwargs: Dict[str, Any] = {"as_type": "span", "name": name, "input": input_data or {}}
    if trace_context:
        kwargs["trace_context"] = trace_context

    with lf.start_as_current_observation(**kwargs) as span:
        yield span


def score_trace(request_id: str, name: str, value: float, comment: str = "") -> None:
    lf = get_langfuse()
    if lf is None:
        return
    trace_id = langfuse_trace_id_var.get() or resolve_trace_id(lf, request_id)
    try:
        lf.create_score(
            name=name,
            value=value,
            trace_id=trace_id,
            comment=comment or None,
            data_type="NUMERIC",
        )
    except Exception as exc:
        logger.debug("langfuse_score_failed", extra={"error": str(exc)})