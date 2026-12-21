"""Sign D2 evidence envelopes and write them to collector log groups.

Private keys stay in process memory. Log lines contain the signed envelope only.
A missing emitter configuration disables emission and does not change authorization.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import threading
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import BaseModel, ConfigDict, Field

LOG = logging.getLogger("seir.d2")
_LOCK = threading.Lock()
_LAST = None

SOURCES = {
    "jwt": ("D2_JWT_KEY", "D2_JWT_KEY_ID", "D2_JWT_LOG_GROUP"),
    "opa": ("D2_OPA_KEY", "D2_OPA_KEY_ID", "D2_OPA_LOG_GROUP"),
    "mcp": ("D2_MCP_KEY", "D2_MCP_KEY_ID", "D2_MCP_LOG_GROUP"),
    "crewai": ("D2_CREWAI_KEY", "D2_CREWAI_KEY_ID", "D2_CREWAI_LOG_GROUP"),
    "langgraph": ("D2_LANGGRAPH_KEY", "D2_LANGGRAPH_KEY_ID", "D2_LANGGRAPH_LOG_GROUP"),
    "aws": ("D2_AWS_KEY", "D2_AWS_KEY_ID", "D2_AWS_LOG_GROUP"),
}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class RawEvent(_Strict):
    schema_version: str = "1.0"
    event_id: UUID
    incident_id: UUID
    correlation_id: UUID
    source: str
    event_type: str = Field(min_length=3, max_length=100)
    observed_at: datetime
    outcome: str
    actor_ref: str
    resource_ref: str
    summary: str
    evidence_ref: str
    source_verified: bool = False


def canonical(data: dict) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")


def _stamp() -> datetime:
    global _LAST
    now = datetime.now(timezone.utc)
    if _LAST is not None and now <= _LAST:
        now = _LAST + timedelta(microseconds=1)
    _LAST = now
    return now


def _stream_name(source: str) -> str:
    task = os.environ.get("HOSTNAME", "local")
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in task)[:80]
    return f"{source}/{safe or 'local'}"


class Emitter:
    def __init__(self, keys: dict[str, tuple[str, Ed25519PrivateKey, str]], sink=None):
        self._keys = keys
        self._sink = sink

    def emit(self, *, source: str, incident_id: UUID, correlation_id: UUID, event_type: str,
             outcome: str, actor_ref: str, resource_ref: str, summary: str) -> str:
        key_id, private, group = self._keys[source]
        event = RawEvent(
            event_id=uuid4(), incident_id=incident_id, correlation_id=correlation_id,
            source=source, event_type=event_type, observed_at=_stamp(), outcome=outcome,
            actor_ref=actor_ref, resource_ref=resource_ref, summary=summary,
            evidence_ref=f"{source}/{event_type}", source_verified=False,
        )
        dumped = event.model_dump(mode="json")
        signature = base64.b64encode(private.sign(canonical(dumped))).decode("ascii")
        line = json.dumps({
            "envelope_version": "1.0",
            "source": source,
            "key_id": key_id,
            "event": dumped,
            "signature_b64": signature,
        }, separators=(",", ":"), ensure_ascii=True)
        if self._sink is not None:
            self._sink(source, group, line)
        else:
            _publish(group, _stream_name(source), line)
        return line


def _publish(group: str, stream: str, line: str) -> None:
    import boto3
    client = boto3.client("logs", region_name=os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1")
    with _LOCK:
        try:
            client.create_log_stream(logGroupName=group, logStreamName=stream)
        except client.exceptions.ResourceAlreadyExistsException:
            pass
        client.put_log_events(
            logGroupName=group,
            logStreamName=stream,
            logEvents=[{"timestamp": int(datetime.now(timezone.utc).timestamp() * 1000), "message": line}],
        )


def emitter_from_environment(sources: tuple[str, ...] | None = None) -> Emitter | None:
    if os.environ.get("D2_EMIT") != "yes":
        return None
    wanted = sources or tuple(SOURCES)
    keys = {}
    for source in wanted:
        key_env, id_env, group_env = SOURCES[source]
        raw = base64.b64decode(os.environ[key_env], validate=True)
        keys[source] = (os.environ[id_env], Ed25519PrivateKey.from_private_bytes(raw), os.environ[group_env])
        if not keys[source][2].startswith("/aws/ecs/"):
            raise RuntimeError("D2 log group must start with /aws/ecs/")
    return Emitter(keys)


def safe_emit(emitter: Emitter | None, **fields) -> None:
    if emitter is None:
        return
    try:
        emitter.emit(**fields)
    except Exception:
        LOG.info(json.dumps({"component": "d2_emitter", "outcome": "error", "reason_code": "EMIT_FAILED"}))
