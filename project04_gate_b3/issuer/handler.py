"""Classroom RS256 issuer for Gate B3. The MCP gateway never holds this signing key."""
from __future__ import annotations

import base64
import hmac
import json
import os
import time
from urllib.parse import parse_qs

import boto3
import jwt
from cryptography.hazmat.primitives import serialization
from jwt.algorithms import RSAAlgorithm

ISSUER = os.environ["ISSUER"].rstrip("/")
AUDIENCE = os.environ["MCP_AUDIENCE"]
BANK_AUDIENCE = os.environ["BANK_AUDIENCE"]
REVIEW_AUDIENCE = os.environ.get("REVIEW_AUDIENCE", "https://mcp-auth.seir-b3.internal/review")
CLIENT_ID = os.environ["CLIENT_ID"]
GATEWAY_CLIENT_ID = os.environ.get("GATEWAY_CLIENT_ID", "classroom-gateway")
REVIEWER_CLIENT_ID = os.environ.get("REVIEWER_CLIENT_ID", "classroom-reviewer")
KID = os.environ.get("ISSUER_KID", "b3-classroom")
SIGNING_SECRET_ARN = os.environ["SIGNING_SECRET_ARN"]
CLIENT_SECRET_ARN = os.environ["CLIENT_SECRET_ARN"]
GATEWAY_CLIENT_SECRET_ARN = os.environ.get("GATEWAY_CLIENT_SECRET_ARN", "")
REVIEWER_CLIENT_SECRET_ARN = os.environ.get("REVIEWER_CLIENT_SECRET_ARN", "")

_secrets = boto3.client("secretsmanager")
_signing_key = None
_client_secret = None
_gateway_secret = None
_reviewer_secret = None


def _load() -> None:
    global _signing_key, _client_secret, _gateway_secret, _reviewer_secret
    if _signing_key is None:
        pem = _secrets.get_secret_value(SecretId=SIGNING_SECRET_ARN)["SecretString"]
        _signing_key = serialization.load_pem_private_key(pem.encode(), password=None)
    if _client_secret is None:
        _client_secret = _secrets.get_secret_value(SecretId=CLIENT_SECRET_ARN)["SecretString"]
    if _gateway_secret is None and GATEWAY_CLIENT_SECRET_ARN:
        _gateway_secret = _secrets.get_secret_value(SecretId=GATEWAY_CLIENT_SECRET_ARN)["SecretString"]
    if _reviewer_secret is None and REVIEWER_CLIENT_SECRET_ARN:
        _reviewer_secret = _secrets.get_secret_value(SecretId=REVIEWER_CLIENT_SECRET_ARN)["SecretString"]


def _response(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(body, separators=(",", ":")),
    }


def _jwks() -> dict:
    public = _signing_key.public_key()
    jwk = json.loads(RSAAlgorithm.to_jwk(public))
    jwk.update({"kid": KID, "use": "sig", "alg": "RS256"})
    return {"keys": [jwk]}


def _form(event: dict) -> dict[str, str]:
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()
    parsed = parse_qs(body, keep_blank_values=True)
    return {key: values[-1] for key, values in parsed.items()}


def _credentials(form: dict[str, str], headers: dict) -> tuple[str, str]:
    supplied_id = form.get("client_id", "")
    supplied_secret = form.get("client_secret", "")
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    if auth.startswith("Basic "):
        try:
            decoded = base64.b64decode(auth[6:]).decode()
            supplied_id, supplied_secret = decoded.split(":", 1)
        except (ValueError, UnicodeDecodeError):
            return "", ""
    return supplied_id, supplied_secret


def _matches(supplied_id: str, supplied_secret: str, expected_id: str, expected_secret: str | None) -> bool:
    if not expected_secret or not hmac.compare_digest(supplied_id, expected_id):
        return False
    return hmac.compare_digest(supplied_secret, expected_secret)


def _token(lab_case: str) -> str:
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "sub": "student01",
        "aud": AUDIENCE,
        "exp": now + 600,
        "iat": now,
        "nbf": now - 5,
        "client_id": CLIENT_ID,
        "scope": "banking:read",
        "roles": ["ledger_observer"],
        "account_ids": [1001],
        "token_use": "access",
    }
    if lab_case == "wrong_audience":
        claims["aud"] = BANK_AUDIENCE
    elif lab_case == "expired":
        claims["exp"] = now - 120
        claims["iat"] = now - 180
        claims["nbf"] = now - 180
    elif lab_case == "compliance_reviewer":
        claims["roles"] = ["compliance_reviewer"]
    elif lab_case != "valid":
        raise ValueError("unsupported lab case")
    return jwt.encode(claims, _signing_key, algorithm="RS256", headers={"kid": KID})


def _reviewer_token() -> str:
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "sub": "classroom-reviewer",
        "aud": REVIEW_AUDIENCE,
        "exp": now + 600,
        "iat": now,
        "nbf": now - 5,
        "client_id": REVIEWER_CLIENT_ID,
        "scope": "incident:review",
        "roles": ["incident_reviewer"],
        "token_use": "review",
    }
    return jwt.encode(claims, _signing_key, algorithm="RS256", headers={"kid": KID})


def _subject_claims(subject_token: str) -> dict:
    if not isinstance(subject_token, str) or subject_token.count(".") != 2 or len(subject_token) > 8192:
        raise ValueError("invalid_subject")
    claims = jwt.decode(
        subject_token,
        _signing_key.public_key(),
        algorithms=["RS256"],
        audience=AUDIENCE,
        issuer=ISSUER,
        options={"require": ["iss", "sub", "aud", "exp", "iat", "nbf"]},
        leeway=30,
    )
    if claims.get("token_use") != "access" or claims.get("client_id") != CLIENT_ID:
        raise ValueError("invalid_subject")
    if claims.get("scope") != "banking:read":
        raise ValueError("invalid_subject")
    accounts = claims.get("account_ids")
    roles = claims.get("roles")
    if not isinstance(accounts, list) or any(type(item) is not int or item <= 0 for item in accounts):
        raise ValueError("invalid_subject")
    if not isinstance(roles, list) or any(not isinstance(item, str) for item in roles):
        raise ValueError("invalid_subject")
    return claims


def _bank_token(subject: dict) -> str:
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "sub": subject["sub"],
        "aud": BANK_AUDIENCE,
        "exp": min(int(subject["exp"]), now + 300),
        "iat": now,
        "nbf": now - 5,
        "client_id": GATEWAY_CLIENT_ID,
        "scope": "banking:read",
        "roles": subject["roles"],
        "account_ids": subject["account_ids"],
        "token_use": "bank_workload",
        "act": {"sub": GATEWAY_CLIENT_ID},
    }
    return jwt.encode(claims, _signing_key, algorithm="RS256", headers={"kid": KID})


def handler(event, _context):
    _load()
    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    path = event.get("rawPath", "")
    if method == "GET" and path in ("/jwks.json", "/.well-known/jwks.json"):
        return _response(200, _jwks())
    if method == "GET" and path == "/.well-known/oauth-authorization-server":
        return _response(200, {
            "issuer": ISSUER,
            "token_endpoint": ISSUER + "/token",
            "jwks_uri": ISSUER + "/jwks.json",
            "grant_types_supported": [
                "client_credentials",
                "urn:ietf:params:oauth:grant-type:token-exchange",
            ],
            "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
        })
    if method == "POST" and path == "/token":
        form = _form(event)
        headers = event.get("headers") or {}
        supplied_id, supplied_secret = _credentials(form, headers)
        grant = form.get("grant_type")
        if grant == "client_credentials" and _matches(supplied_id, supplied_secret, CLIENT_ID, _client_secret):
            try:
                token = _token(form.get("lab_case", "valid"))
            except ValueError:
                return _response(400, {"error": "invalid_request"})
            return _response(200, {"access_token": token, "token_type": "Bearer", "expires_in": 600})
        if grant == "client_credentials" and _matches(supplied_id, supplied_secret, REVIEWER_CLIENT_ID, _reviewer_secret):
            if form.get("lab_case", "reviewer") != "reviewer":
                return _response(400, {"error": "invalid_request"})
            return _response(200, {"access_token": _reviewer_token(), "token_type": "Bearer", "expires_in": 600})
        if grant == "urn:ietf:params:oauth:grant-type:token-exchange" and _matches(
            supplied_id, supplied_secret, GATEWAY_CLIENT_ID, _gateway_secret
        ):
            if form.get("audience") != BANK_AUDIENCE:
                return _response(400, {"error": "invalid_target"})
            if form.get("subject_token_type") != "urn:ietf:params:oauth:token-type:access_token":
                return _response(400, {"error": "invalid_request"})
            try:
                subject = _subject_claims(form.get("subject_token", ""))
                token = _bank_token(subject)
            except (ValueError, jwt.InvalidTokenError):
                return _response(400, {"error": "invalid_grant"})
            return _response(200, {
                "access_token": token,
                "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
                "token_type": "Bearer",
                "expires_in": 300,
            })
        return _response(401, {"error": "invalid_client"})
    return _response(404, {"error": "not_found"})
