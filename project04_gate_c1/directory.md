# **Project 04 — Proposed directory structure (Gate C1)**

**Status:** design proposal; the files below are NOT implemented in this gate.

```text
module3/project04_secure_mcp/
├── gate_c1/
│   ├── architecture.md
│   ├── directory.md
│   └── README.md
├── common/
│   └── schemas/
│       ├── incident.py
│       ├── evidence.py
│       ├── specialist_report.py
│       ├── policy_decision.py
│       └── approval.py
├── incident_api/
│   ├── app.py
│   ├── auth.py
│   └── inbox.py
├── workflow/
│   ├── graph.py
│   ├── state.py
│   ├── transitions.py
│   ├── checkpoint.py
│   ├── idempotency.py
│   └── worker.py
├── crews/
│   ├── crew.py
│   ├── agents/
│   │   ├── evidence.py
│   │   ├── security.py
│   │   ├── risk.py
│   │   └── compliance.py
│   └── tasks/
│       └── investigate.py
├── integrations/
│   ├── mcp_client.py
│   ├── opa_client.py
│   ├── bedrock_client.py
│   └── evidence_store.py
├── infra/
│   ├── terraform/
│   ├── ecs/
│   └── policies/
├── tests/
│   ├── unit/
│   ├── contract/
│   ├── integration/
│   └── resilience/
└── docs/
    ├── threat_model.md
    ├── runbook.md
```

---

## **Ownership rules**

- `workflow/`: LangGraph durable lifecycle owner; only this layer moves incident states.
- `crews/`: CrewAI coordinates specialist analysis and returns a strict structured report; no checkpoint or transition write authority.
- `common/schemas/`: Pydantic v2 contract source of truth shared by local packages.
- `integrations/mcp_client.py`: read-only client of authenticated MCP gateway; no direct PostgreSQL access.
- `incident_api/`: identity, ingress validation and idempotent submission.
- `infra/`: independently scoped IAM, network, checkpoints DB, SQS, ECS services.

---

## **Non-goals for C1**

No live AWS deployment; no new public ALB; no transfer tools; no CrewAI or LangGraph execution yet.

---

## **Student note**

The tree above is the logical ownership map. Later course packages keep the folder names `project04_gate_c2`, `project04_gate_c3`, and `project04_gate_c4` rather than one combined `project04_secure_mcp` tree. The ownership rules still apply: only the workflow layer moves incident state, and the MCP client has no PostgreSQL access.

The C1 review record is [**`architecture.md`**](architecture.md#14-gate-c1-review-record). Evidence is [**`evidence/c1-architecture-review.txt`**](evidence/c1-architecture-review.txt).
