"""Collect one live MCP denial through the B3 gateway. No ledger writes."""
from __future__ import annotations

import os
import ssl
from datetime import datetime, timezone
from uuid import UUID, uuid4

import httpx

from common.schemas.contracts import Evidence, IncidentEvent, Severity
from workflows.signed_evidence import EvidenceUnverified, verify_live_denial


def _required(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise RuntimeError(name + " is required for live MCP ingestion")
    return value


def gateway_tls() -> ssl.SSLContext:
    # Passing cadata to create_default_context replaces the system trust store.
    # The public issuer and the classroom gateway therefore use separate clients.
    context = ssl.create_default_context()
    context.load_verify_locations(cadata=_required("BANK_READ_CA_PEM"))
    return context


def mint_observer_token() -> str:
    issuer = _required("MCP_ISSUER").rstrip("/")
    client_id = _required("ISSUER_CLIENT_ID")
    client_secret = _required("ISSUER_CLIENT_SECRET")
    with httpx.Client(verify=True, timeout=15, follow_redirects=False, trust_env=False) as issuer_client:
        token_response = issuer_client.post(
            issuer + "/token",
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
                "lab_case": "valid",
            },
        )
    if token_response.status_code != 200:
        raise RuntimeError("classroom issuer rejected the incident client")
    token = token_response.json().get("access_token")
    if not isinstance(token, str):
        raise RuntimeError("classroom issuer returned no access token")
    return token


def call_account_summary(token: str, account_id: int, *, incident_id: UUID | None = None, correlation_id: UUID | None = None) -> httpx.Response:
    mcp_url = _required("PRIVATE_MCP_URL")
    audience = _required("MCP_AUDIENCE")
    if not mcp_url.startswith("https://") or audience != "https://mcp-auth.seir-b3.internal/mcp":
        raise RuntimeError("live MCP target is not the classroom gateway")
    headers = {
        "authorization": "Bearer " + token,
        "content-type": "application/json",
        "accept": "application/json",
    }
    if incident_id is not None and correlation_id is not None:
        headers["x-incident-id"] = str(incident_id)
        headers["x-correlation-id"] = str(correlation_id)
    with httpx.Client(verify=gateway_tls(), timeout=15, follow_redirects=False, trust_env=False) as client:
        return client.post(
            mcp_url,
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "get_account_summary",
                    "arguments": {"account_id": account_id, "purpose": "investigation"},
                },
            },
        )


def collect_denied_account_event() -> IncidentEvent:
    incident_id = uuid4()
    correlation_id = uuid4()
    token = mint_observer_token()
    denied = call_account_summary(token, 9999, incident_id=incident_id, correlation_id=correlation_id)
    if denied.status_code != 403:
        raise RuntimeError("live gateway did not deny the out-of-scope account")
    echoed = denied.headers.get("x-correlation-id", "")
    if echoed != str(correlation_id):
        raise RuntimeError("gateway correlation id did not match the incident")
    if token in denied.text:
        raise RuntimeError("gateway response echoed the access token")
    try:
        verify_live_denial(incident_id, correlation_id)
    except EvidenceUnverified as exc:
        raise RuntimeError("signed gateway denial was not verified") from exc
    observed = datetime.now(timezone.utc)
    evidence = (
        Evidence(
            evidence_id="live-opa-deny",
            source="opa",
            event_type="account_access_denied",
            observed_at=observed,
            summary="Signed OPA denial verified for account 9999.",
            severity=Severity.HIGH,
            correlation_id=correlation_id,
            verified=True,
        ),
        Evidence(
            evidence_id="live-mcp-deny",
            source="mcp",
            event_type="mcp_tool_denied",
            observed_at=observed,
            summary="Signed MCP block verified before any bank read.",
            severity=Severity.HIGH,
            correlation_id=correlation_id,
            verified=True,
        ),
    )
    return IncidentEvent(
        incident_id=incident_id,
        correlation_id=correlation_id,
        tenant_id="seir-classroom",
        description="Live MCP gateway denied an out-of-scope synthetic account read.",
        received_at=observed,
        evidence=evidence,
    )
