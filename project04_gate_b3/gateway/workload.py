"""Exchange a verified MCP access token for a bank-audience workload token.

The gateway never mints JWTs and never forwards the client bearer to the bank.
"""
from __future__ import annotations

import os
from urllib.parse import urlsplit

import httpx


class TokenExchangeFailed(Exception):
    pass


def _token_url() -> str:
    issuer = os.environ.get("MCP_ISSUER", "").rstrip("/")
    parsed = urlsplit(issuer)
    if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
        raise TokenExchangeFailed("issuer_unconfigured")
    return issuer + "/token"


async def exchange_for_bank(subject_token: str) -> str:
    client_id = os.environ.get("GATEWAY_CLIENT_ID", "")
    client_secret = os.environ.get("GATEWAY_CLIENT_SECRET", "")
    audience = os.environ.get("BANK_AUDIENCE", "")
    if not client_id or len(client_secret) < 16 or len(audience) < 8:
        raise TokenExchangeFailed("gateway_client_unconfigured")
    if not isinstance(subject_token, str) or subject_token.count(".") != 2 or len(subject_token) > 8192:
        raise TokenExchangeFailed("invalid_subject_token")
    try:
        async with httpx.AsyncClient(timeout=5, follow_redirects=False, trust_env=False) as client:
            response = await client.post(
                _token_url(),
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "subject_token": subject_token,
                    "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
                    "audience": audience,
                },
            )
    except httpx.HTTPError as exc:
        raise TokenExchangeFailed("issuer_unavailable") from exc
    if response.status_code != 200:
        raise TokenExchangeFailed("exchange_rejected")
    try:
        body = response.json()
    except ValueError as exc:
        raise TokenExchangeFailed("exchange_rejected") from exc
    token = body.get("access_token") if isinstance(body, dict) else None
    if not isinstance(token, str) or token.count(".") != 2 or token == subject_token:
        raise TokenExchangeFailed("exchange_rejected")
    return token
