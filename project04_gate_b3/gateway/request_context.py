"""Per-request correlation and bank workload token for the loopback MCP hop.

The proxy sets these headers. They are not identity assertions by themselves.
The bank token is accepted only because this MCP listener is loopback-only.
"""
from __future__ import annotations

from contextvars import ContextVar
from uuid import UUID

from contracts.audit import parse_id

_correlation: ContextVar[UUID | None] = ContextVar("seir_correlation", default=None)
_bank_token: ContextVar[str | None] = ContextVar("seir_bank_token", default=None)


def bind_request(correlation_header: str | None, authorization: str | None):
    correlation = parse_id(correlation_header)
    token = None
    if authorization and authorization.startswith("Bearer ") and "," not in authorization:
        supplied = authorization[7:].strip()
        if supplied and len(supplied) <= 8192:
            token = supplied
    return _correlation.set(correlation), _bank_token.set(token)


def reset_request(tokens) -> None:
    correlation_token, bank_token = tokens
    _correlation.reset(correlation_token)
    _bank_token.reset(bank_token)


def current_correlation() -> UUID | None:
    return _correlation.get()


def current_bank_token() -> str | None:
    return _bank_token.get()
