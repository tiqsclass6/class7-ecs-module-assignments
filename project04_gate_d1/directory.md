# **Gate D1 directory map**

## Instructor additions

- `evidence/contracts.py` — strict Pydantic v2 contracts, enums, manifest invariants.
- `evidence/pipeline.py` — JSONL parsing, redaction, correlation, deterministic ordering, SHA-256 chain and verification.
- `evidence/cli.py` — build and verify commands.
- `evidence_output/d1-manifest.json` — generated sample; not cloud evidence.
- `fixtures/synthetic_trace.jsonl` — six-source synthetic incident timeline.
- `tests/test_pipeline.py` — safety and tamper tests.
- `architecture.md` — boundaries and cryptographic limitations.
- `README.md` — student objectives, execution and Definition of Done.
- `requirements.txt` — local dependency list.

## Student additions

- `scripts/d1_local_proof.py`
- `evidence/d1-local-proof.txt`
- `evidence/d1-manifest.json`
