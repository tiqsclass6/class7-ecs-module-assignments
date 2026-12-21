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
CLIENT_ID = os.environ["CLIENT_ID"]
KID = os.environ.get("ISSUER_KID", "b3-classroom")
SIGNING_SECRET_ARN = os.environ["SIGNING_SECRET_ARN"]
CLIENT_SECRET_ARN = os.environ["CLIENT_SECRET_ARN"]

_secrets = boto3.client("secretsmanager")
_signing_key = None
_client_secret = None


def _load() -> None:
    global _signing_key, _client_secret
    if _signing_key is None:
        pem = _secrets.get_secret_value(SecretId=SIGNING_SECRET_ARN)["SecretString"]
        _signing_key = serialization.load_pem_private_key(pem.encode(), password=None)
    if _client_secret is None:
        _client_secret = _secrets.get_secret_value(SecretId=CLIENT_SECRET_ARN)["SecretString"]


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


def _authorized(form: dict[str, str], headers: dict) -> bool:
    supplied_id = form.get("client_id", "")
    supplied_secret = form.get("client_secret", "")
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    if auth.startswith("Basic "):
        try:
            decoded = base64.b64decode(auth[6:]).decode()
            supplied_id, supplied_secret = decoded.split(":", 1)
        except (ValueError, UnicodeDecodeError):
            return False
    if not hmac.compare_digest(supplied_id, CLIENT_ID):
        return False
    return hmac.compare_digest(supplied_secret, _client_secret)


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
            "grant_types_supported": ["client_credentials"],
            "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
        })
    if method == "POST" and path == "/token":
        form = _form(event)
        headers = event.get("headers") or {}
        if form.get("grant_type") != "client_credentials" or not _authorized(form, headers):
            return _response(401, {"error": "invalid_client"})
        try:
            token = _token(form.get("lab_case", "valid"))
        except ValueError:
            return _response(400, {"error": "invalid_request"})
        return _response(200, {"access_token": token, "token_type": "Bearer", "expires_in": 600})
    return _response(404, {"error": "not_found"})
