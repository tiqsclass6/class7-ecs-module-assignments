# **Gate C3 directory map**

- `common/schemas/contracts.py`: unchanged C2 strict IncidentEvent, Evidence, Finding and SpecialistReport.
- `crews/`: C2 specialist adapter and deterministic/live coordinators.
- `fixtures/incident.json`: synthetic HIGH incident.
- `tests/test_contracts.py`: inherited C2 contract suite.
- `tests/test_workflow_contracts.py`: C3 pure decision tests.
- `tests/test_langgraph_integration.py`: real LangGraph restart/resume integration test; skips if SDK not installed.
- `workflows/contracts.py`: typed human decision and state helpers.
- `workflows/graph.py`: LangGraph StateGraph, bounded specialist node, human interrupt and transitions.
- `workflows/cli.py`: persistent checkpoint CLI (start / inspect / resume).
- `requirements.txt`: Pydantic, pytest, LangGraph, SQLite saver.
- `requirements-live.txt`: optional CrewAI for real model mode.

---

## **Student additions**

- `evidence/c3-local-proof.txt`: pytest and lifecycle results.
- `evidence/c3-inspect-*.json`: redacted checkpoint snapshots from the local proof.
- `scripts/c3_local_proof.py`: fresh-process start, inspect, reject, approve, and duplicate-start checks.
