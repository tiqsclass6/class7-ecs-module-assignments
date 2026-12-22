# **Gate D3 — Controlled Adversarial Investigation Architecture**

---

## **Design intent**

An authenticated, deliberately underprivileged **ledger-observer** tries `get_account_summary(account_id=9999)` when entitled only to account 1001. OPA denies, MCP refuses forwarding, specialist analysis reports a policy violation, LangGraph checkpoints a human-review case, a *separate* ECS task resumes the incident, and D2 gathers signed six-source evidence. Everything is synthetic data; student testing is permitted only within the approved instructor-owned VPC.

![D3 controlled adversarial investigation. One denied request travels JWT validation, OPA, MCP and the C4 case, every stage emits a signed event, and D2 and D1 turn the events into a verified manifest.](diagrams/d3-adversarial-investigation.svg)

**Current executable package:** only a deterministic simulation of these states, plus the D1/D2 evidence engine. The linked arrows into actual B3 and C4 require future authenticated instrumentation and live testing. A signed fixture can prove fixture key possession only.

---

## **Ownership and privilege boundaries**

| **Component**    | Owns                                                        | Must not do                                                     |
| ---------------- | ----------------------------------------------------------- | --------------------------------------------------------------- |
| **JWT verifier** | JWT issuer/JWKS/audience/exp/scope validation               | Treat ID tokens as banking authorizations                       |
| **OPA**          | Decision on signed account entitlement                      | Grant access when policy service is unavailable                 |
| **MCP gateway**  | Verified, approved read tool execution                      | Pass user tokens to unrelated downstream services, write ledger |
| **CrewAI**       | Bounded specialist analysis, validated reports              | Advance workflow state or modify bank DB                        |
| **LangGraph**    | Durable lifecycle, checkpoints and human interruption       | Assume arbitrary reviewer string is authenticated               |
| **AWS observer** | ECS task/deployment observations                            | Assert simulated restarts were real                             |
| **D2 collector** | IAM-authorized CloudWatch reads and pinned key verification | Treat IAM log transport as authenticated log emitter            |
| **D1 manifest**  | Hash chain and correlation                                  | Claim full-log completeness or protected external anchoring     |

---

## **Deterministic offline threat tests**

- Unauthorized account ID should produce policy DENY and MCP block; no financial tools exist.
- Pydantic forbids extra arguments, unsupported tool names and valid-entitlement test setups.
- Event coverage is seven events across six source types (second LangGraph record is review rejection).
- Cross-incident IDs and wrong-target account evidence are rejected.
- Signatures use distinct ephemeral Ed25519 source keys; source ID must match trusted registry.
- Tampered manifest, missing receipts or local fixture receipts fail the live evidence format checker.

---

## **Real integration completion criteria**

1. Actual B3 JWT validation (real IdP access token, not fixture) and policy denial with `403`-equivalent MCP result.
2. Network proof: B3 proxy cannot be bypassed through old A4 or direct MCP loopback ports.
3. Actual C4 persistent PostgresSaver checkpoint state survives a new ECS task; reviewer is authenticated independently and case ID stable.
4. Real signed emitters installed with separate protected private keys; independently provisioned pinned trust registry.
5. D2 IAM CloudWatch collection produces verifiable six-source manifest and independent completeness caveat.
6. Banking ledger unchanged before/after; no transfer invoked; fail closed when OPA unavailable.
7. Incident trace and the limits of source/collector/anchor trust documented in evidence report.

---

## **Failure behavior**

![D3 failure behavior workflow. OPA unavailable is denied, a malformed event is quarantined, a missing signed emitter marks coverage incomplete, a missing restart checkpoint fails the test, no entitlement is denied, an unauthenticated reviewer cannot bind approval, and secrets are redacted before signing.](diagrams/d3-failure-behavior-workflow.svg)
