# **SEIR Foundations — Project 04 / Gate C1**

---

## **Goal**

Design the multi-agent investigation runtime. The fixed standard is **CrewAI for specialist coordination, LangGraph for durable incident lifecycle, Pydantic v2 for contracts, MCP for read-only tools, and OPA for independent authorization**.

---

## **Deliverables**

- `architecture.md`: logical and ECS deployment architecture, responsibility boundaries, state machine, contracts, threat model, recovery requirements and acceptance criteria.
- `directory.md`: proposed package structure, with explicit ownership of state and agent roles.

---

## **Student assignment**

1. Read both files and identify which component is allowed to advance an incident's status.
2. Explain why a CrewAI specialist must not write financial data or set LangGraph checkpoint state.
3. Draw the trust boundaries between incident API, worker, MCP gateway, banking adapter and two PostgreSQL databases.
4. Design one denied MCP request, one lost-worker recovery test and one duplicate-event test.
5. Explain how to preserve a common `correlation_id` from the originating event to the final evidence record.
6. Complete the C1 architecture checklist before starting C2.

---

## **Prerequisites**

Existing Lab 03 / Project 04 A and B implementation packages. Live B3 identity, TLS, OPA and read-only role tests must be passed before integrating a real model-backed Crew against cloud workloads. For C1, no AWS resources or costs are required.

---

## **Instructor note**

C1 is a design gate, not proof that the CrewAI or LangGraph programs run. We intentionally do not create Jira epics for C2–C4 until planning is approved. Existing parent: M3-5; C1 story: M3-15.

---

## **Gate C1 completion record (T.I.Q.S., 2026-12-20)**

**Result: design review complete.** LangGraph is the only component allowed to advance incident status. CrewAI returns a validated report and does not write the ledger or checkpoint state. C1 created no AWS resources.

The six assignment answers, the trust-boundary diagram, the three designed tests, and the checked architecture checklist are in [**`architecture.md`**](architecture.md#14-gate-c1-review-record). Evidence: [**`evidence/c1-architecture-review.txt`**](evidence/c1-architecture-review.txt).

Open items carried forward at the C1 review: the B3 bank hop still uses the shared service token, the proxy correlation id is not propagated to the bank, classroom certificates expire 2026-12-27 21:40 GMT, and the Lab 03 HTTP ALB remains. Gate C2 is next and stays local.

A 2026-12-21 retest replaced the shared bank token, propagated one correlation id, and rotated the classroom certificates to 2026-12-28 04:39 GMT. The Lab 03 HTTP ALB resource remains, with ingress closed. See [**`../project04_gate_b3/evidence/b3-open-items-retest.txt`**](../project04_gate_b3/evidence/b3-open-items-retest.txt).

---

## **Screenshots**

This image is a view of the gate's design document, not runtime output. Account IDs, the console identity, account-bearing ARNs, security group IDs and local paths are removed. See the [**Artifacts section of the Lab 04 README**](../README.md#artifacts) for how the images were made.

### **1. C1 acceptance criteria, document view (design gate, not runtime output)**

![C1 acceptance criteria, document view (design gate, not runtime output)](images/01-acceptance-criteria.png)
