# **Gate C2 — file map**

```text
project04_gate_c2/
├── common/
│   └── schemas/
│       └── contracts.py        # IncidentEvent / Evidence / Finding / SpecialistReport
├── crews/
│   ├── deterministic.py        # reproducible role simulation, no model calls
│   ├── live.py                 # opt-in CrewAI 4-agent implementation
│   └── runner.py               # boundary for future LangGraph node
├── evidence/
│   ├── c2-local-proof.txt      # pytest, demo, and proof results
│   └── c2-demo.json            # deterministic `SpecialistReport` for the classroom fixture
├── fixtures/
│   └── incident.json           # unverified synthetic MCP denial fixture
├── tests/
│   └── test_contracts.py       # contract, denial and output-integrity tests
├── scripts/
│   └── c2_local_proof.py       # local definition-of-done checks in deterministic mode
├── demo.py                     # exercise entry point
├── directory.md                # this file
├── pytest.ini                  # repo-local module imports
├── README.md                   # student runbook and security limitations
├── requirements-live.txt       # opt-in CrewAI runtime dependency
└── requirements.txt            # deterministic unit-test requirements
```

`common.schemas` is the only source of truth for contracts in C2. When combining gates, resolve shared module paths explicitly; don't copy divergent schemas into multiple service repos.

---

## **Student additions**

- `scripts/c2_local_proof.py`: local definition-of-done checks in deterministic mode.
- `evidence/c2-local-proof.txt`: pytest, demo, and proof results.
- `evidence/c2-demo.json`: deterministic `SpecialistReport` for the classroom fixture.
