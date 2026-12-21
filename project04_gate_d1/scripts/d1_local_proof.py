"""Repeat the Gate D1 definition-of-done checks against the synthetic fixture."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evidence.contracts import Manifest
from evidence.pipeline import assemble, decode_line, load_jsonl, verify
from pydantic import ValidationError

fixture = ROOT / "fixtures" / "synthetic_trace.jsonl"
events = load_jsonl(fixture.read_text(encoding="utf-8"))
manifest = assemble(events)
assert verify(manifest)
assert manifest.event_count == 6
assert [source.value for source in manifest.sources] == ["aws", "crewai", "jwt", "langgraph", "mcp", "opa"]
assert manifest.all_sources_verified is False
assert str(manifest.incident_id) == "e90f70bf-08a5-4c15-8e8e-67828b91ed31"
assert str(manifest.correlation_id) == "d8e56740-a0cf-4ac8-90ba-6351388cc002"
assert all(record.event.source_verified is False for record in manifest.records)

tampered = json.loads(manifest.model_dump_json())
tampered["records"][1]["event"]["summary"] = "Modified after hashing"
assert verify(Manifest.model_validate_json(json.dumps(tampered))) is False

bad = json.loads(fixture.read_text(encoding="utf-8").splitlines()[0])
bad["source"] = "forged-issuer"
try:
    decode_line(json.dumps(bad))
except ValidationError:
    pass
else:
    raise SystemExit("forged source was accepted")

out = ROOT / "evidence_output"
out.mkdir(exist_ok=True)
(out / "d1-manifest.json").write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
print("D1_PROOF_OK")
print("records", manifest.event_count)
print("sources", ",".join(source.value for source in manifest.sources))
print("correlation", manifest.correlation_id)
print("all_sources_verified", manifest.all_sources_verified)
print("final", manifest.final_sha256)
print("tamper_rejected", True)
print("forged_source_rejected", True)