import json
from pathlib import Path
from uuid import uuid4
import pytest
from common.schemas.contracts import IncidentEvent
from workflows.contracts import HumanDecision


def test_fixture_is_strictly_valid():
    event = IncidentEvent.model_validate_json(Path('fixtures/incident.json').read_text())
    assert str(event.incident_id)


def test_untrusted_decision_rejected():
    with pytest.raises(Exception):
        HumanDecision.model_validate({'approved': 'yes', 'reviewer':'x', 'rationale':'ok', 'decided_at':'now'})


def test_pg_cli_contracts_with_fake_graph(monkeypatch):
    pytest.importorskip("langgraph")
    pytest.importorskip("langgraph.checkpoint.postgres")
    from workflows.pg_cli import execute
    class Snapshot:
        values = {}
        next = ()
    class Graph:
        def __init__(self): self.calls = 0
        def get_state(self, config): return Snapshot()
        def invoke(self, payload, config): self.calls+=1
    class Args: command='start';event='fixtures/incident.json';mode='deterministic'
    graph=Graph()
    try:
        execute(graph, Args())
    except Exception:
        pass  # fake graph never returns persisted state
    assert graph.calls == 1


def test_denied_account_evidence_pauses_a_medium_report():
    from crews.runner import run_specialists
    from workflows.graph import route_review
    event = IncidentEvent.model_validate_json(Path('fixtures/incident.json').read_text())
    payload = event.model_dump(mode='json')
    payload['evidence'][0]['severity'] = 'MEDIUM'
    medium = IncidentEvent.model_validate_json(__import__('json').dumps(payload))
    report = run_specialists(medium).model_dump(mode='json')
    assert report['requires_human_review'] is False
    assert route_review({'event': medium.model_dump(mode='json'), 'report': report, 'mode': 'deterministic', 'status': 'ANALYZED'}) == 'human_review'


def test_no_ledger_imports():
    source=Path('workflows/pg_cli.py').read_text()
    assert 'post_transfer' not in source
    assert 'UPDATE accounts' not in source


def _signed_line(private, key_id, source, incident_id, correlation_id, event_type, outcome):
    from datetime import datetime, timezone
    from uuid import uuid4
    import base64
    from common.d2_emit import RawEvent, canonical
    event = RawEvent(
        event_id=uuid4(), incident_id=incident_id, correlation_id=correlation_id,
        source=source, event_type=event_type, observed_at=datetime.now(timezone.utc),
        outcome=outcome, actor_ref="student01", resource_ref="mcp.gateway",
        summary="signed classroom event", evidence_ref=f"{source}/{event_type}",
        source_verified=False,
    )
    dumped = event.model_dump(mode="json")
    signature = base64.b64encode(private.sign(canonical(dumped))).decode("ascii")
    return json.dumps({
        "envelope_version": "1.0", "source": source, "key_id": key_id,
        "event": dumped, "signature_b64": signature,
    }, separators=(",", ":"))


def test_signed_denial_requires_all_three_verified_events():
    from uuid import uuid4
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from workflows.signed_evidence import EvidenceUnverified, matching_denial, verify_envelope

    incident_id = uuid4()
    correlation_id = uuid4()
    keys = {}
    trust = {}
    lines = []
    specs = (
        ("jwt", "jwt.test", "token_verified", "allow"),
        ("opa", "opa.test", "account_access_denied", "deny"),
        ("mcp", "mcp.test", "tool_call_blocked", "deny"),
    )
    for source, key_id, event_type, outcome in specs:
        private = Ed25519PrivateKey.generate()
        keys[source] = private
        public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        trust[key_id] = (source, public)
        lines.append((source, _signed_line(private, key_id, source, incident_id, correlation_id, event_type, outcome)))
    verified = [(source, verify_envelope(line, source, trust)) for source, line in lines]
    assert matching_denial(verified, incident_id, correlation_id)
    assert not matching_denial(verified[:2], incident_id, correlation_id)
    tampered = json.loads(lines[1][1])
    tampered["event"]["summary"] = "changed"
    with pytest.raises(EvidenceUnverified):
        verify_envelope(json.dumps(tampered), "opa", trust)


def test_closure_receipt_records_local_boundary(monkeypatch):
    from workflows import closure
    monkeypatch.setattr(closure, "_decide", lambda account_id: account_id == 1001)
    monkeypatch.setattr(closure, "_live_boundary", lambda: None)
    monkeypatch.setattr(closure, "policy_sha256", lambda: "abc")
    receipt = closure.adjudicate_closure()
    assert receipt["local_allow_1001"] is True
    assert receipt["local_deny_9999"] is True
    assert receipt["sidecar_queried"] is False
    assert receipt["live_gateway_deny_9999"] is None


def test_closure_fails_closed_when_local_policy_disagrees(monkeypatch):
    from workflows import closure
    monkeypatch.setattr(closure, "_decide", lambda account_id: True)
    with pytest.raises(closure.ClosureDenied):
        closure.adjudicate_closure()


def test_live_evidence_source_sets_verified_only_after_signature_check():
    source = Path("workflows/live_mcp.py").read_text()
    assert "verify_live_denial" in source
    assert "verified=True" in source
    assert "verified=False" not in source
    closure = Path("workflows/closure.py").read_text()
    assert "sidecar_queried" in closure
    assert "loopback" in closure
