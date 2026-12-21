# **SEIR Foundations — Module 3 / Project 04 / Gate C1**

---

## **CrewAI Specialist Coordination + LangGraph Durable Incident Architecture**

**Status:** Architecture reviewed for Gate C1 by T.I.Q.S. on 2026-12-20. Not deployed. See [section 14](#14-gate-c1-review-record). **Jira:** M3-15 (child of M3-5). **Date:** 2026-12-20.  
**Design constraint:** Synthetic banking data only. No autonomous ledger writes, unbounded execution, or bypass of MCP/OPA.

---

## **1. Purpose and inherited baseline**

This gate defines the incident-investigation architecture that will consume the secure banking MCP tools introduced in Project 04 Gate A and protected by the OAuth/OIDC + OPA enforcement boundary designed in Gate B. Gate A/B packages were created previously, but live AWS integration/identity verification must be completed separately. Gate C1 **does not** deploy an agent runtime.

Inherited planned/delivered-code boundaries:

- Lab 03: FastAPI + compiled GnuCOBOL financial logic; PostgreSQL `accounts`, `transfers`, `ledger_entries`; ledger remains authoritative.
- A2/A3/A4: fixed, read-only bank adapter, Pydantic tool schemas, correlation IDs and private MCP hosting.
- B2/B3/B4: JWT verifier, OPA policy decisions and TLS-protected private entry, with production-equivalent validation still outstanding.
- C1 introduces **design only** for CrewAI specialist coordination, LangGraph durable lifecycle and workflow-specific storage.

---

## **2. Architecture decision records (ADRs)**

| **ADR**    | Decision                                                                | Why / constraint                                                                                                                                        |
| ---------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **C1-001** | **LangGraph is the single owner of incident lifecycle state**           | One authority for retries, transitions, interrupts, checkpoints and resume.                                                                             |
| **C1-002** | **CrewAI is a bounded specialist-analysis subprocess**                  | CrewAI coordinates Evidence, Security, Risk and Compliance specialists; it returns a validated report, never independently drives incident transitions. |
| **C1-003** | **Pydantic v2 strict DTOs on every external or inter-service boundary** | Reject malformed identifiers, unknown fields and poorly structured LLM outputs.                                                                         |
| **C1-004** | **OPA is authoritative for tool execution policy**                      | Agent prompts and CrewAI task assignments confer no privileges. All MCP calls still pass gateway authentication and authorization.                      |
| **C1-005** | **Distinct PostgreSQL checkpoint storage**                              | Use separate `seir_workflow` database (or separate RDS instance), principals, security groups and retention; no mixing with financial ledger tables.    |
| **C1-006** | **Agents cannot move money or execute arbitrary SQL**                   | MCP allowlist exposes bounded read tools; transaction authority remains with protected banking APIs.                                                    |
| **C1-007** | **Human approval precedes consequential operations**                    | Tool execution and remediation require explicit independent policy/approval checks, durable approval records and idempotency.                           |
| **C1-008** | **Use task-local bounded analysis and independent task rollout**        | No permanent swarm of one ECS service per specialist; a CrewAI invocation can coordinate several logical specialists in one worker.                     |

---

## **3. Logical deployment and communication**

```mermaid
flowchart TB
  Reviewer[Authorized Investigator / Instructor]
  Events[CloudWatch / Security Findings / EventBridge]
  Entry[Private Incident Ingress API]
  LG[LangGraph Workflow Worker]
  CS[(Checkpoint DB - workflow only)]
  Crew[CrewAI Specialist Crew]
  MCP[Authenticated MCP Gateway + OPA]
  Bank[Protected Banking Read API]
  Ledger[(RDS Financial Ledger)]
  Evidence[(S3 Evidence Archive)]
  Audit[Structured Audit Logs]
  Reviewer --> Entry
  Events --> Entry
  Entry -->|Pydantic IncidentEvent| LG
  LG <-->|thread_id = incident_id| CS
  LG -->|bounded analysis input| Crew
  Crew -->|scoped tools| MCP
  MCP -->|OPA-approved reads| Bank
  Bank --> Ledger
  Crew -->|Pydantic SpecialistReport| LG
  LG -->|evidence references| Evidence
  LG -->|human approval task| Reviewer
  LG --> Audit
  MCP --> Audit
```

**Transport:** ingress private/authenticated and TLS-terminated; API-to-worker signed workload identity. MCP uses Gate B's OAuth/OPA boundary. Between new ECS services, implement TLS and identity rather than relying only on security-group membership. Legacy public lab HTTP routes require separate review; never treat them as a trusted incident channel.

**ECS placement:**

1. Existing MCP Gateway Fargate task (JWT proxy + loopback MCP runtime + OPA sidecar as specified in B3).
2. Existing Banking Read Adapter Fargate service; only it may access the read-only banking DB principal.
3. **New** Incident API service, private Fargate task, receives authorized events and operator requests.
4. **New** Workflow Worker Fargate service, SQS-triggered, runs LangGraph and a bounded CrewAI crew invocation; optional autoscaling by queue depth.
5. **New** PostgreSQL checkpoint database with separate users/network paths (recommended independent RDS for production-like isolation; separate DB on lab RDS acceptable for class with strict separation).
6. Managed: SQS (work scheduling, DLQ), Secrets Manager, KMS, CloudWatch, S3 evidence store, optionally Bedrock for the specialists.

No cross-cluster network access is implicitly trusted. ECS service/task role boundaries, TLS, token audiences, and OPA permissions are evaluated independently.

---

## **4. Responsibility ownership**

| **Component**                   | Owns                                                                             | Does not own                                                       |
| ------------------------------- | -------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| **Incident API**                | Authentication, input validation, admission, enqueue                             | Workflow state or financial decisions                              |
| **LangGraph**                   | Incident lifecycle, checkpoint/resume, retry state, approval suspension          | Financial ledger balances; specialist coordination within the Crew |
| **CrewAI**                      | Specialist role assignment, bounded investigation, structured analysis           | Persistent incident status; freeform cloud actions                 |
| **Pydantic**                    | Validation and schema serialization                                              | Policy authorization                                               |
| **MCP + OPA**                   | Tool discovery, authenticated requests, policy decisions, enforced tool boundary | Authority to mutate ledger                                         |
| **Banking FastAPI**             | Domain calculations, read API and governed ledger operations                     | Agent workflow state                                               |
| **PostgreSQL checkpoint store** | Durable graph snapshots, approvals metadata references                           | Banking's authoritative records                                    |
| **S3 evidence archive**         | Immutable-style/versioned evidence artefacts after validation                    | Agent decision authority                                           |

---

## **5. Incident state machine**

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> VALIDATED: schema + identity OK
  RECEIVED --> REJECTED: invalid / unauthorized
  VALIDATED --> EVIDENCE_COLLECTION
  EVIDENCE_COLLECTION --> ANALYSIS: evidence gathered
  EVIDENCE_COLLECTION --> RETRY_WAIT: transient failure
  ANALYSIS --> POLICY_REVIEW: specialist report validated
  ANALYSIS --> RETRY_WAIT: transient error
  POLICY_REVIEW --> HUMAN_REVIEW: action requires approval
  POLICY_REVIEW --> COMPLETED: report-only case
  POLICY_REVIEW --> REJECTED: denied by policy
  HUMAN_REVIEW --> COMPLETED: approved report/closed
  HUMAN_REVIEW --> REJECTED: denied / expired
  RETRY_WAIT --> EVIDENCE_COLLECTION: controlled resume
  RETRY_WAIT --> FAILED: retry budget exhausted
  COMPLETED --> [*]
  REJECTED --> [*]
  FAILED --> [*]
```

**Rule:** No specialist can set the authoritative incident status. CrewAI returns `SpecialistReport`, and a LangGraph transition function validates and advances the state. `HUMAN_REVIEW` is a durable pause; operator identity, decision and reason are recorded in separately validated approval evidence. No side effect is automatically replayed after recovery.

**Example workflow config:** `thread_id = incident_id` for LangGraph checkpoint lookup, with tenant/context boundary in namespace where appropriate. Use durable checkpointing appropriate to the selected LangGraph version; a crash test must prove resume. Keep checkpoint migrations/backups separate from bank data.

---

## **6. Specialist roster (CrewAI)**

| **Specialist**        | Authorized task                                                      | Allowed tools                                                                     |
| --------------------- | -------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| **EvidenceCollector** | Gather bounded, provenance-tagged event and ledger references        | `get_account_summary`, `get_transaction_history` within authorized account scopes |
| **SecurityAnalyst**   | Identify suspicious tool invocations, role misuse and policy denials | Approved audit/evidence reads only                                                |
| **RiskAnalyst**       | Estimate severity/impact with explicit assumptions                   | Validated evidence and policy context                                             |
| **ComplianceAnalyst** | Map evidence to educational control references; state gaps           | Bounded evidence records; no certification claims                                 |

First iteration uses deterministic or fixture-backed evidence for repeatable grading. Later model-backed investigation can use Bedrock with cost/token budgets and tool-call caps. Never allow agent-generated tool names, URLs, SQL, policies, approval outcomes or account entitlements to be accepted without independent validation.

---

## **7. Data contracts (Pydantic v2)**

All contracts set `extra='forbid'`; security-sensitive requests use strict typing, bounded lengths and enums. Prefer ISO 8601 timestamps and UUIDs; no secret fields in serialized audit records.

### **`IncidentEvent`**

- `schema_version`: semantic version identifier
- `incident_id`: UUID, globally unique for this synthetic incident
- `correlation_id`: UUID propagated through services
- `tenant_id`: nonblank bounded identifier
- `event_type`: enumerated trusted event type
- `occurred_at`: UTC timestamp
- `severity`: enum `LOW|MEDIUM|HIGH|CRITICAL`
- `resource_refs`: allowlisted, bounded identifiers
- `evidence_refs`: list of external evidence references, never raw sensitive payloads
- `initiator`: authenticated issuer/subject mapped by service; never trust client-provided role

### **`SpecialistReport`**

- `incident_id`, `correlation_id`, `run_id`: UUIDs
- `agent_reports`: bounded list of specialist summaries
- `findings`: typed findings with provenance reference and confidence
- `recommendations`: typed, **nonexecuting** recommendations
- `model_metadata`: model identifier, latency/token counts, version, prompt/template digest
- `actions_executed`: must be empty for Gate C

### **`IncidentState` (LangGraph State)**

- incident identifiers + schema_version
- lifecycle status enum
- current evidence reference list
- latest validated SpecialistReport reference
- policy decision reference; approval reference
- attempt count / next retry timestamp / terminal reason
- state version and timestamp

### **`PolicyDecision`, `ApprovalRecord`, `EvidenceEnvelope`**

- `PolicyDecision`: actor, action, resource, purpose, decision enum, policy version/hash, correlation_id
- `ApprovalRecord`: named approver subject, decision, time, scope, expiry and immutable decision ID
- `EvidenceEnvelope`: artifact ID, content hash, observed_at, source, collection method, chain-of-custody trace IDs

Use separate request models from storage models and response models. A model validating its own final text is not an authorization control; OPA and backend enforcement remain mandatory.

---

## **8. Lifecycle execution contract**

1. Incident API validates the authenticated caller and `IncidentEvent` then inserts an idempotent inbox record keyed by `(tenant_id, incident_id)`.
2. API queues an opaque incident reference to SQS; no secrets or sensitive event payloads in queue body.
3. Worker acquires a lease/conditional claim per incident and loads/checkpoints LangGraph state.
4. Graph transitions to EVIDENCE_COLLECTION and obtains approved MCP evidence, preserving correlation IDs.
5. Graph invokes CrewAI analysis **once per deterministic analysis version** (bounded max steps, budget and timeout). CrewAI returns a Pydantic `SpecialistReport` only.
6. Graph independently validates provenance, report structure, policy decisions and transition criteria.
7. Graph completes report-only cases or durably interrupts for human approval. No unapproved infrastructure remediation in C1.
8. Audit events contain `incident_id`, `correlation_id`, `thread_id`, `run_id`, `schema_version`, component, outcome and policy version; never bearer tokens, customer data or raw prompts by default.

---

## **9. Failure, retry and idempotency**

- **ECS worker killed:** LangGraph reloads durable checkpoint; resume from recorded state; no repeated side effects.
- **CrewAI timeout:** bounded retry with exponential backoff; after budget exhausted -> FAILED with recorded reason.
- **MCP/OPA outage:** read call fails closed, incident enters retry path; no invented evidence on timeout.
- **Invalid specialist output:** reject Pydantic report; retry within budget or fail with explicit schema reason.
- **Duplicate events:** inbox idempotency on incident ID and tenant; same event fingerprint replay is a no-op, differing payload raises conflict.
- **Checkpoint corruption/unavailable:** refuse to progress; log failure, alert operator; no in-memory silent fallback in deployed environment.
- **Concurrent workers:** lease or transactional claim and optimistic state version prevents split-brain advancement.
- **Approval:** bound to actor, incident ID, action digest and policy version; expiry and replay protections required.
- **Evidence output:** object key/manifest checksum ties evidence to workflow step; reports never represent uncollected evidence as observed.

---

## **10. Threat model / negative tests**

| **Threat**                                       | Enforcement                                                            | Required test                                                                |
| ------------------------------------------------ | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| **Prompt asks CrewAI to transfer money**         | No write tools, role privilege separation, independent OPA             | Tool discovery contains only approved reads; attempt is denied               |
| **Tool result prompt injection**                 | Treat evidence as untrusted data; schema validation and tool allowlist | Inject malicious instructions in synthetic field, prove no privileged action |
| **Agent forges `admin` in payload**              | JWT-derived principal and OPA policies, never trust asserted role      | Forged field rejected / ignored, denial logged                               |
| **Agent sends unrestricted SQL**                 | Gateway has no arbitrary SQL tool and no RDS connectivity              | Direct SQL attempt rejected                                                  |
| **Checkpoint replay / duplicate queue delivery** | idempotency + lease + versioned transitions                            | Duplicate does not duplicate specialist call or decision                     |
| **OPA unreachable**                              | default deny                                                           | No MCP read succeeds                                                         |
| **Worker restart mid-analysis**                  | LangGraph checkpointing                                                | Resume from saved state, preserve incident identity                          |
| **Data exfiltration via audit**                  | structured allowlisted logs and masking                                | secret-like fixtures absent from logs                                        |
| **Unapproved approval**                          | identity-bound durable approval record                                 | same approval for another incident rejected                                  |

---

## **11. C1 acceptance criteria**

### **Architecture acceptance (C1)**

- [x] Review confirms one owner of workflow state: LangGraph.
- [x] CrewAI invocation boundary and output contract documented.
- [x] MCP/OPA trust boundary is not bypassed by workers.
- [x] Banking ledger and checkpoint store have independent principals/schema and ownership.
- [x] Pydantic contract fields and forbidden actions documented.
- [x] Incident state transitions, retries, failure cases and approvals are explicit.
- [x] ECS network/dataflow diagram reviewed; no public agent endpoint by default.
- [x] Threat matrix and future executable tests approved.
- [x] No production/live AWS deployment claimed.

### **Planned follow-on gates**

- **C2:** Pydantic contract package, CrewAI agents and mock/deterministic tests.
- **C3:** LangGraph durable workflow, PostgreSQL checkpointer, SQS worker, restart/resume, human interrupt.
- **C4:** Integrate private ECS worker with Gate B MCP/OPA, CloudWatch/S3 evidence and end-to-end adversarial/operational checks.

---

## **12. Decision on workflow persistence**

For the classroom, a **separate database on the existing RDS instance** is an acceptable cost/complexity compromise, but must use a distinct DB user, explicit grants, encryption, backup expectations and no access to banking accounts/transfers tables. For a stronger security lesson, use a second private RDS PostgreSQL instance. **Never use the banking ledger's schema as the LangGraph checkpoint store.**

---

## **13. Links / technical sources**

- CrewAI tasks + Pydantic outputs: <https://github.com/crewAIInc/crewAI/blob/main/docs/edge/en/concepts/tasks.mdx>
- LangGraph checkpointing and persistence: <https://docs.langchain.com/oss/python/langgraph/persistence>
- LangGraph checkpointers: <https://reference.langchain.com/python/langgraph/checkpoints>
- MCP authorization specification: <https://modelcontextprotocol.org/specification/2026-07-28/basic/authorization>
- Existing banking code: <https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/seir_module3_lab03_gate04>
- Project epic: <https://theowaf.atlassian.net/browse/M3-5>
- Gate C1 story: <https://theowaf.atlassian.net/browse/M3-15>

---

## **14. Gate C1 review record**

**Reviewer:** T.I.Q.S. **Date:** 2026-12-20. **Course source:** SEIR-Foundations `0d8ada2`, `project04_gate_c1/architecture.md` and `directory.md`.

This review accepts the C1 design. It does not run CrewAI or LangGraph, create workflow storage, or change AWS. Gate B3 and Gate B4 live identity, TLS, OPA, and reader checks already passed on 2026-12-20. Those results are recorded in [`../project04_gate_b4/evidence/b4-live-proof.txt`](../project04_gate_b4/evidence/b4-live-proof.txt). They are a prerequisite for a later model-backed crew against cloud workloads. They are not evidence that the C1 runtime exists.

### **Baseline used by this review**

- Lab 03, the A4 stack, B3, the classroom issuer, and the TLS secret remain. C1 adds no cost.
- Before this review, the A4 bank service and the Lab 03 application service were scaled to desired and running count 0. A4 MCP stayed at 0. B3 gateway and bank stayed at 1. RDS stayed available and private.
- B3 still authenticates the gateway to the bank with the shared `BANK_READ_TOKEN`. The bank adapter still does not check token `account_ids`.
- B4 finding B4-F2 is still open: the proxy correlation id is not the id the MCP tool sends to the bank.
- Classroom TLS certificates expire 2026-12-27 21:40 GMT. The Lab 03 HTTP ALB is still present.
- A later stack update can restore desired counts from the templates. C1 does not reconcile that drift.

### **1. Who may advance an incident status**

Only a LangGraph transition may advance the authoritative incident status. The incident API authenticates the caller, validates `IncidentEvent`, writes the idempotent inbox record, and enqueues an opaque reference. It does not set lifecycle state. CrewAI returns a `SpecialistReport`. Pydantic checks that report. OPA decides tool calls. None of those steps is a status transition.

The graph may advance only after it has validated the report against the originating event, including matching `incident_id` and `correlation_id`, and after policy or approval criteria for that transition are recorded. `HUMAN_REVIEW` is a durable pause. A specialist summary, a model claim, or an operator string is not enough to leave that pause.

Course C3 uses a narrower status set: `RECEIVED`, `VALIDATED`, `ANALYZED`, `AWAITING_REVIEW`, `COMPLETED`, `REJECTED`, `FAILED`. That set is acceptable for the local C3 gate only if the mapping to this design is written down. `ANALYZED` stands in for evidence collection plus analysis. `AWAITING_REVIEW` stands in for `HUMAN_REVIEW`. C3 does not yet model `EVIDENCE_COLLECTION`, `POLICY_REVIEW`, or `RETRY_WAIT`. Those states remain required before a deployed worker can claim the C1 lifecycle.

### **2. Why a CrewAI specialist must not write financial data or checkpoint state**

The ledger is the banking system's record. Only the banking read adapter holds `seir_bank_reader`, and that role is SELECT-only. A specialist that wrote balances, transfers, or SQL would cross the Gate A boundary and would make the investigation able to change the facts it is supposed to explain. Gate C also requires `actions_executed` to stay empty.

Checkpoint state is the recovery authority. If a specialist wrote LangGraph checkpoints, a retry could resume from a status the graph never validated, and two writers could advance the same `thread_id`. CrewAI is a bounded analysis call. Its output is untrusted until the graph validates the `SpecialistReport`. The course C2 constructors give specialists no MCP, shell, database, or cloud tools. That restriction stays in force for C1. A later live evidence path may let the worker call MCP. It still may not let the specialist write the checkpoint or the ledger.

### **3. Trust boundaries**

```mermaid
flowchart LR
  Caller[Authorized operator or event source]
  API[Incident API]
  Queue[SQS opaque incident reference]
  Worker[Workflow worker]
  Graph[LangGraph transitions]
  Crew[CrewAI specialists]
  Checkpoints[(Workflow PostgreSQL)]
  MCP[B3 MCP gateway JWT and OPA]
  Bank[Banking read adapter]
  Ledger[(Lab 03 ledger PostgreSQL)]

  Caller -->|authenticated IncidentEvent| API
  API -->|tenant_id and incident_id inbox| Queue
  Queue --> Worker
  Worker --> Graph
  Graph -->|bounded analysis input| Crew
  Crew -->|SpecialistReport only| Graph
  Graph -->|thread_id equals incident_id| Checkpoints
  Worker -->|workload identity, banking:read| MCP
  MCP -->|OPA allow, separate bank credential| Bank
  Bank -->|SELECT only| Ledger
```

Boundary rules:

| **Boundary**                           | Allowed                                                                                            | Forbidden                                                            |
| -------------------------------------- | -------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| **Caller to incident API**             | Authenticated, schema-valid synthetic incident                                                     | Client-supplied role, raw ledger rows, public agent URL              |
| **Incident API to worker**             | Opaque incident reference on SQS                                                                   | Secrets, tokens, or checkpoint writes in the queue body              |
| **LangGraph to checkpoint PostgreSQL** | Dedicated workflow principal and schema                                                            | Ledger tables, `seir_bank_reader`, bank admin credential             |
| **Worker to MCP gateway**              | Separate workload identity, audience `https://mcp-auth.seir-b3.internal/mcp`, scope `banking:read` | Direct RDS, bank port 8765, client token reuse, prompt-supplied role |
| **MCP gateway to bank adapter**        | Existing B3 TLS hop and service credential                                                         | Caller bearer token, arbitrary SQL                                   |
| **Bank adapter to ledger PostgreSQL**  | `seir_bank_reader` SELECT                                                                          | Workflow principal, INSERT, UPDATE, DELETE                           |
| **CrewAI to every store**              | None                                                                                               | Checkpoint writes, ledger writes, status changes                     |

The workflow database and the ledger database are different trust domains even if a later class exercise places both on one RDS instance. They need different users, grants, and network paths. The course C4 package chooses a separate workflow RDS instance and a `workflow_app` role. That is the C4 target. C3 may use local SQLite only. Neither gate may store checkpoints in the ledger schema.

The section 3 diagram shows the crew calling MCP. Course C2 and the current C4 package do not do that yet. C4's fixture investigation is not a live MCP evidence pipeline, and the C4 task is specified with no bank RDS access and no banking credentials. Until a later gate adds a worker MCP client, evidence collection stays outside the crew. When that client is added, it belongs to the worker under LangGraph, and every call still passes the B3 gateway and OPA.

No C1 service is public. The Lab 03 HTTP ALB remains a separate legacy surface and is not an incident channel.

### **4. Designed tests**

These tests are approved for later gates. C1 does not execute them.

**Denied MCP request.** A worker with a valid B3 identity calls `get_account_summary` for account 9999, which is outside the token `account_ids`. Expected: gateway returns 403, OPA denial is audited, the bank adapter is not treated as an authorization bypass, and the incident does not enter analysis with invented ledger facts. A second case calls an unknown tool such as `transfer_funds` and expects 400 with no bank call. If OPA is unavailable, the read fails closed with 503. In every case `actions_executed` stays empty and the incident moves to retry or failure, not to a completed report.

**Lost-worker recovery.** Start one synthetic incident and let LangGraph checkpoint after validation or after a validated report is stored, before the next status write. Stop that worker. A new worker loads the checkpoint with `thread_id` equal to `incident_id`. Expected: the same `incident_id` and `correlation_id` resume, a specialist call already recorded is not repeated, no ledger row changes, and a missing or corrupt checkpoint refuses progress. There is no in-memory fallback. C3 proves this locally with SQLite. C4 must prove it with the workflow PostgreSQL checkpointer after task replacement.

**Duplicate event.** Submit the same `(tenant_id, incident_id)` and the same payload fingerprint twice. Expected: one inbox record, one analysis, one decision, and the second submit is a no-op. Submit the same `incident_id` with a different payload and expect a conflict, not an overwrite. Redeliver the SQS message while the first worker holds the lease. Expected: the second worker does not advance status and does not start a second specialist run.

### **5. Preserving one `correlation_id`**

The originating `IncidentEvent.correlation_id` is the id that must appear on the final evidence record. The incident API accepts that id only inside a validated event, stores it with the inbox record, and checkpoints it with the graph state. The SQS message carries the incident reference. The worker loads `correlation_id` from durable state.

`thread_id` stays equal to `incident_id`. `run_id` identifies one analysis attempt. Neither value replaces `correlation_id`. Course C2 already rejects a report or evidence item whose `correlation_id` differs from the event.

Every later record copies that same id: graph audit, MCP request, bank request, `SpecialistReport`, approval record, and evidence envelope. Logs stay on allowlisted fields. Correlation is not a reason to log a token, a secret, or a ledger payload.

The running B3 path does not yet meet this rule. The proxy creates one correlation id, and the MCP tool creates another id for the bank hop. B4 recorded proxy id `3ca6813a-204d-4082-a8ec-c98b595c8b6d` and tool id `72782671-c199-4f31-8cc2-58b3f925ea16`. A live investigation cannot claim one id from the incident event through the bank read until the proxy id is forwarded to the gateway tool and the bank adapter. C1 records that gap. It does not close it.

### **Follow-on constraints**

- C2 stays local and deterministic by default. A live CrewAI run needs an explicit cost acknowledgement and still returns an untrusted report.
- C3 owns local durable transitions and human review. The reviewer string in the course package is not authenticated identity.
- C4 needs Lab 03 networking, the ECS cluster, RDS, and the B3 gateway. It also needs the TLS certificates revalidated before 2026-12-27 21:40 GMT.
- The shared bank token, missing adapter `account_ids` check, and split correlation id remain open before any production claim.
- No C1, C2, or C3 result is an AWS deployment.

### **Definition of done**

- [x] One owner of workflow state confirmed: LangGraph. Section 1 of this review.
- [x] CrewAI invocation boundary and `SpecialistReport` contract documented. Sections 2, 6, and 7.
- [x] MCP/OPA boundary is not bypassed by workers. Section 3 of this review. Live worker MCP ingestion is not implemented yet.
- [x] Ledger and checkpoint store have independent principals and ownership. Section 3 and section 12. C4 target is a separate workflow database.
- [x] Pydantic fields and forbidden actions documented. Section 7. `actions_executed` stays empty in Gate C.
- [x] State transitions, retries, failures, and approvals are explicit. Section 5 and section 9. C3's narrower status names are mapped above.
- [x] ECS network and dataflow reviewed. No public agent endpoint. The Lab 03 ALB is excluded from the incident path.
- [x] Threat matrix and the three designed tests approved for later execution. Section 10 and section 4 of this review.
- [x] No production or live AWS deployment claimed for C1.

Evidence: [`evidence/c1-architecture-review.txt`](evidence/c1-architecture-review.txt).
