"""Verify signed gateway denial events before specialist evidence is marked verified.

The C4 task reads CloudWatch with its task role and checks Ed25519 signatures
against pinned public keys. A matching HTTP 403 alone does not set verified.
"""
from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from common.d2_emit import RawEvent, canonical

TRUST_PATH = Path(__file__).resolve().parents[1] / "trust" / "d2-public.json"
REQUIRED = (
    ("jwt", "token_verified", "allow", "mcp.gateway"),
    ("opa", "account_access_denied", "deny", "account/9999"),
    ("mcp", "tool_call_blocked", "deny", "tool/get_account_summary"),
)
LOG_GROUPS = {
    "jwt": "D2_JWT_LOG_GROUP",
    "opa": "D2_OPA_LOG_GROUP",
    "mcp": "D2_MCP_LOG_GROUP",
}


class EvidenceUnverified(Exception):
    pass


def load_trust(path: Path | None = None) -> dict[str, tuple[str, bytes]]:
    target = path or Path(os.environ.get("D2_PUBLIC_TRUST", str(TRUST_PATH)))
    try:
        document = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise EvidenceUnverified("public trust file unavailable") from exc
    if set(document) != {"keys"} or not isinstance(document["keys"], list):
        raise EvidenceUnverified("public trust file invalid")
    keys: dict[str, tuple[str, bytes]] = {}
    for item in document["keys"]:
        if not isinstance(item, dict) or set(item) != {"key_id", "source", "public_key_b64"}:
            raise EvidenceUnverified("public trust file invalid")
        try:
            raw = base64.b64decode(item["public_key_b64"], validate=True)
            Ed25519PublicKey.from_public_bytes(raw)
        except (ValueError, TypeError) as exc:
            raise EvidenceUnverified("public trust file invalid") from exc
        if item["key_id"] in keys:
            raise EvidenceUnverified("public trust file invalid")
        keys[item["key_id"]] = (item["source"], raw)
    return keys


def verify_envelope(line: str, expected_source: str, trust: dict[str, tuple[str, bytes]]) -> RawEvent:
    try:
        envelope = json.loads(line)
    except ValueError as exc:
        raise EvidenceUnverified("signed envelope invalid") from exc
    if not isinstance(envelope, dict) or set(envelope) != {
        "envelope_version", "source", "key_id", "event", "signature_b64"
    }:
        raise EvidenceUnverified("signed envelope invalid")
    if envelope.get("envelope_version") != "1.0" or envelope.get("source") != expected_source:
        raise EvidenceUnverified("signed envelope source mismatch")
    key = trust.get(envelope.get("key_id"))
    if key is None or key[0] != expected_source:
        raise EvidenceUnverified("signed envelope key is not trusted")
    try:
        event = RawEvent.model_validate_json(json.dumps(envelope["event"]))
    except Exception as exc:
        raise EvidenceUnverified("signed event invalid") from exc
    if event.source != expected_source or event.source_verified:
        raise EvidenceUnverified("signed event invalid")
    message = canonical(event.model_dump(mode="json"))
    try:
        signature = base64.b64decode(envelope["signature_b64"], validate=True)
        Ed25519PublicKey.from_public_bytes(key[1]).verify(signature, message)
    except (ValueError, InvalidSignature, TypeError) as exc:
        raise EvidenceUnverified("signature verification failed") from exc
    return event


def matching_denial(events: list[tuple[str, RawEvent]], incident_id: UUID, correlation_id: UUID) -> bool:
    found = set()
    for source, event in events:
        if event.incident_id != incident_id or event.correlation_id != correlation_id:
            continue
        for required_source, event_type, outcome, resource_ref in REQUIRED:
            if (
                source == required_source
                and event.event_type == event_type
                and event.outcome == outcome
                and event.resource_ref == resource_ref
            ):
                found.add(required_source)
    return found == {"jwt", "opa", "mcp"}


def fetch_lines(correlation_id: UUID, *, client=None, start_ms: int | None = None, end_ms: int | None = None) -> list[tuple[str, str]]:
    groups = {}
    for source, env_name in LOG_GROUPS.items():
        group = os.environ.get(env_name, "")
        if not group.startswith("/aws/ecs/"):
            raise EvidenceUnverified("signed evidence log group is not configured")
        groups[source] = group
    if client is None:
        import boto3
        client = boto3.client(
            "logs",
            region_name=os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1",
        )
    now_ms = int(time.time() * 1000)
    window_end = end_ms if end_ms is not None else now_ms + 1000
    window_start = start_ms if start_ms is not None else window_end - 15 * 60 * 1000
    pattern = '"' + str(correlation_id) + '"'
    lines: list[tuple[str, str]] = []
    for source, group in groups.items():
        token = None
        seen = set()
        while True:
            request = {
                "logGroupName": group,
                "startTime": window_start,
                "endTime": window_end,
                "filterPattern": pattern,
                "limit": 50,
            }
            if token:
                request["nextToken"] = token
            try:
                response = client.filter_log_events(**request)
            except Exception as exc:
                raise EvidenceUnverified("signed evidence log read failed") from exc
            for item in response.get("events", []):
                message = item.get("message")
                if isinstance(message, str):
                    lines.append((source, message))
            next_token = response.get("nextToken")
            if not next_token or next_token == token or next_token in seen:
                break
            seen.add(next_token)
            token = next_token
    return lines


def verify_live_denial(incident_id: UUID, correlation_id: UUID, *, client=None, trust=None, sleeper=time.sleep, attempts: int = 20) -> None:
    registry = trust if trust is not None else load_trust()
    last_error = "signed denial events were not found"
    for attempt in range(attempts):
        verified: list[tuple[str, RawEvent]] = []
        try:
            lines = fetch_lines(correlation_id, client=client)
            for source, line in lines:
                event = verify_envelope(line, source, registry)
                verified.append((source, event))
            if matching_denial(verified, incident_id, correlation_id):
                return
            last_error = "signed denial events were not found"
        except EvidenceUnverified as exc:
            last_error = str(exc)
            if "signature" in last_error or "not trusted" in last_error or "invalid" in last_error:
                raise
        if attempt + 1 < attempts:
            sleeper(2)
    raise EvidenceUnverified(last_error)
