import base64
import json
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from b3.d2_emit import Emitter, canonical


def test_signed_envelope_omits_private_key_and_verifies():
    private = Ed25519PrivateKey.generate()
    lines = []
    emitter = Emitter({"jwt": ("jwt.lab-2026-12", private, "/aws/ecs/seir-test/jwt")}, sink=lambda *row: lines.append(row))
    incident = uuid4()
    correlation = uuid4()
    line = emitter.emit(
        source="jwt", incident_id=incident, correlation_id=correlation,
        event_type="token_verified", outcome="allow", actor_ref="student01",
        resource_ref="mcp.gateway", summary="Valid JWT with read scope",
    )
    payload = json.loads(line)
    assert payload["event"]["source_verified"] is False
    assert payload["event"]["incident_id"] == str(incident)
    assert "PRIVATE" not in line
    private.public_key().verify(base64.b64decode(payload["signature_b64"]), canonical(payload["event"]))
    assert lines and lines[0][1].startswith("/aws/ecs/")
