"""Bind C4 resume to an externally supplied classroom reviewer token.

The incident task verifies the token. It does not hold the reviewer client
secret and it does not mint the token itself. The reviewer string is not enough.
"""
from __future__ import annotations

import os
from urllib.parse import urlsplit

import jwt
from jwt import PyJWKClient


class ReviewerRejected(Exception):
    pass


def _https(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
        raise ReviewerRejected("reviewer issuer is not configured")
    return url.rstrip("/")


def verify_reviewer_token(token: str) -> str:
    issuer = _https(os.environ.get("MCP_ISSUER", ""))
    audience = os.environ.get("REVIEW_AUDIENCE", "https://mcp-auth.seir-b3.internal/review")
    jwks = _https(os.environ.get("MCP_JWKS_URL", issuer + "/jwks.json"))
    try:
        key = PyJWKClient(jwks, cache_jwk_set=True, lifespan=300, timeout=3).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=audience,
            issuer=issuer,
            options={"require": ["iss", "sub", "aud", "exp", "iat", "nbf"]},
            leeway=30,
        )
    except Exception as exc:
        raise ReviewerRejected("reviewer token invalid") from exc
    roles = claims.get("roles")
    if claims.get("token_use") != "review" or claims.get("scope") != "incident:review":
        raise ReviewerRejected("reviewer token invalid")
    if not isinstance(roles, list) or "incident_reviewer" not in roles:
        raise ReviewerRejected("reviewer role missing")
    subject = claims.get("sub")
    if not isinstance(subject, str) or len(subject) < 3:
        raise ReviewerRejected("reviewer subject missing")
    return subject


def authenticated_reviewer(asserted: str) -> str:
    token = os.environ.get("REVIEWER_TOKEN", "")
    if not isinstance(token, str) or token.count(".") != 2 or len(token) > 8192:
        raise ReviewerRejected("reviewer token is required")
    subject = verify_reviewer_token(token)
    if asserted != subject:
        raise ReviewerRejected("reviewer label does not match the verified principal")
    return subject
