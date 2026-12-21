"""OPA adjudicates closure. Unavailable or inconsistent policy fails closed."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import jwt
from jwt import PyJWKClient

POLICY = Path(__file__).resolve().parents[1] / "policies" / "banking.rego"


class ClosureDenied(Exception):
    pass


def policy_sha256() -> str:
    if not POLICY.is_file():
        raise ClosureDenied("closure policy missing")
    return hashlib.sha256(POLICY.read_bytes()).hexdigest()


def _https(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
        raise ClosureDenied("observer issuer is not configured")
    return url.rstrip("/")


def _observer() -> tuple[str, dict]:
    # Local OPA must use the same verified classroom observer token the live gateway sees.
    from workflows.live_mcp import mint_observer_token

    try:
        token = mint_observer_token()
    except Exception as exc:
        raise ClosureDenied("observer token unavailable") from exc
    issuer = _https(os.environ.get("MCP_ISSUER", ""))
    audience = os.environ.get("MCP_AUDIENCE", "")
    jwks = _https(os.environ.get("MCP_JWKS_URL", issuer + "/jwks.json"))
    if audience != "https://mcp-auth.seir-b3.internal/mcp":
        raise ClosureDenied("observer audience is not the classroom gateway")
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
        raise ClosureDenied("observer token invalid") from exc
    scopes = claims.get("scope")
    roles = claims.get("roles")
    accounts = claims.get("account_ids")
    subject = claims.get("sub")
    client_id = claims.get("client_id")
    if claims.get("token_use") != "access" or not isinstance(scopes, str) or not scopes:
        raise ClosureDenied("observer token invalid")
    if not isinstance(roles, list) or any(not isinstance(item, str) for item in roles):
        raise ClosureDenied("observer token invalid")
    if not isinstance(accounts, list) or any(type(item) is not int or item <= 0 for item in accounts):
        raise ClosureDenied("observer token invalid")
    if not isinstance(subject, str) or not subject or not isinstance(client_id, str) or not client_id:
        raise ClosureDenied("observer token invalid")
    principal = {
        "subject": subject,
        "issuer": claims["iss"],
        "client_id": client_id,
        "scopes": scopes.split(),
        "roles": roles,
        "account_ids": accounts,
    }
    return token, principal


def _decide(principal: dict, account_id: int) -> bool:
    payload = {
        "principal": principal,
        "request": {
            "tool": "get_account_summary",
            "account_id": account_id,
            "purpose": "investigation",
        },
    }
    if not POLICY.is_file():
        raise ClosureDenied("closure policy missing")
    try:
        completed = subprocess.run(
            ["opa", "eval", "--format", "json", "--stdin-input", "--data", str(POLICY), "data.seir.mcp.decision"],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ClosureDenied("closure policy unavailable") from exc
    if completed.returncode != 0:
        raise ClosureDenied("closure policy unavailable")
    try:
        document = json.loads(completed.stdout)
        value = document["result"][0]["expressions"][0]["value"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ClosureDenied("closure policy invalid") from exc
    if not isinstance(value, dict) or type(value.get("allow")) is not bool:
        raise ClosureDenied("closure policy invalid")
    return value["allow"] is True


def _live_boundary(token: str, incident_id: UUID, correlation_id: UUID) -> dict[str, bool]:
    # The B3 OPA sidecar listens on loopback only. Closure rechecks the live
    # gateway decision path instead of opening port 8181.
    if not os.environ.get("PRIVATE_MCP_URL"):
        raise ClosureDenied("live gateway closure check unavailable")
    from workflows.live_mcp import call_account_summary

    try:
        allowed = call_account_summary(token, 1001, incident_id=incident_id, correlation_id=correlation_id)
        denied = call_account_summary(token, 9999, incident_id=incident_id, correlation_id=correlation_id)
    except Exception as exc:
        raise ClosureDenied("live gateway closure check unavailable") from exc
    if token in allowed.text or token in denied.text:
        raise ClosureDenied("live gateway echoed the access token")
    if allowed.headers.get("x-correlation-id") != str(correlation_id):
        raise ClosureDenied("live gateway correlation id did not match the incident")
    if denied.headers.get("x-correlation-id") != str(correlation_id):
        raise ClosureDenied("live gateway correlation id did not match the incident")
    if allowed.status_code != 200 or denied.status_code != 403:
        raise ClosureDenied("live gateway did not confirm the account boundary")
    return {"live_gateway_allow_1001": True, "live_gateway_deny_9999": True}


def adjudicate_closure(incident_id: UUID, correlation_id: UUID) -> dict:
    # Closure is allowed only while the verified observer can read 1001 and cannot read 9999.
    token, principal = _observer()
    if _decide(principal, 1001) is not True or _decide(principal, 9999) is not False:
        raise ClosureDenied("OPA did not confirm the account boundary")
    live = _live_boundary(token, incident_id, correlation_id)
    return {
        "local_policy_sha256": policy_sha256(),
        "local_allow_1001": True,
        "local_deny_9999": True,
        "sidecar_queried": False,
        "live_gateway_allow_1001": live["live_gateway_allow_1001"],
        "live_gateway_deny_9999": live["live_gateway_deny_9999"],
    }
