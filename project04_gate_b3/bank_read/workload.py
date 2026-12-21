"""Verify a bank-audience gateway workload token. Client MCP tokens are rejected."""
from __future__ import annotations

import os
from urllib.parse import urlsplit

import jwt
from jwt import PyJWKClient, InvalidTokenError


class BankAuthFailed(Exception):
    pass


_jwks_client = None


def _client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        jwks_url = os.environ.get("MCP_JWKS_URL", "")
        parsed = urlsplit(jwks_url)
        if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
            raise BankAuthFailed("jwks_unconfigured")
        _jwks_client = PyJWKClient(jwks_url, cache_jwk_set=True, lifespan=300, timeout=3)
    return _jwks_client


def bearer_token(authorization: str | None) -> str | None:
    if not authorization or not authorization.startswith("Bearer ") or "," in authorization:
        return None
    token = authorization[7:].strip()
    if not token or len(token) > 8192 or token.count(".") != 2:
        return None
    return token


def verify_bank_token(token: str) -> dict:
    issuer = os.environ.get("MCP_ISSUER", "").rstrip("/")
    audience = os.environ.get("BANK_AUDIENCE", "")
    gateway_client = os.environ.get("GATEWAY_CLIENT_ID", "")
    if not issuer or len(audience) < 8 or not gateway_client:
        raise BankAuthFailed("bank_auth_unconfigured")
    try:
        key = _client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=audience,
            issuer=issuer,
            options={"require": ["iss", "sub", "aud", "exp", "iat", "nbf"]},
            leeway=30,
        )
    except (InvalidTokenError, jwt.PyJWKClientError, ValueError, KeyError, TypeError) as exc:
        raise BankAuthFailed("invalid_token") from exc
    if claims.get("token_use") != "bank_workload":
        raise BankAuthFailed("invalid_token_use")
    if claims.get("client_id") != gateway_client:
        raise BankAuthFailed("invalid_client")
    if claims.get("scope") != "banking:read":
        raise BankAuthFailed("invalid_scope")
    accounts = claims.get("account_ids")
    if not isinstance(accounts, list) or any(type(item) is not int or item <= 0 for item in accounts):
        raise BankAuthFailed("invalid_accounts")
    return claims


def authorize_account(authorization: str | None, account_id: int) -> dict:
    token = bearer_token(authorization)
    if token is None:
        raise BankAuthFailed("missing_token")
    claims = verify_bank_token(token)
    if account_id not in claims["account_ids"]:
        raise BankAuthFailed("account_denied")
    return claims
