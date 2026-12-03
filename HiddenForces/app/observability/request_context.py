from __future__ import annotations

from contextvars import ContextVar

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
langfuse_trace_id_var: ContextVar[str | None] = ContextVar("langfuse_trace_id", default=None)