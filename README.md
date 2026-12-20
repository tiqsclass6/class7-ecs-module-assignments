# SEIR Foundations — Module 3 / Project 04: Secure Banking MCP Gateway (full build)

**Student:** T.I.Q.S.   **AWS region:** `us-east-1`   **Course source:** [SEIR-Foundations `module3/project04`](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/project04), commit `c2628d9`

This repo builds Project 04 gate by gate, in the course's order. Each gate folder keeps the course's name, so the course's `cd project04_gate_xx` commands work unchanged. Each one adds the student's evidence and notes. All data is synthetic.

## What Project 04 builds

An AI agent should be able to *read* from the Lab 03 banking ledger, but never move money, run SQL or reach the database directly. Project 04 builds the boundary that makes that true, then proves it:

```text
Agent / MCP client
  -> MCP gateway (read-only tools, Pydantic-validated)        Track A
  -> JWT identity + OPA policy, fail closed                    Track B
  -> private banking read adapter (SELECT-only DB role)        Track A
  -> RDS PostgreSQL ledger from Lab 03

CrewAI specialists + LangGraph incident lifecycle              Track C
Correlated, hash-chained security evidence + capstone report   Track D
```

## Progress

| Gate | Topic | Runs on | Status | Evidence |
|---|---|---|---|---|
| [A1](project04_gate_a1/) | Architecture and trust boundaries | Design | ✅ Reviewed 2026-12-20 | [review record](project04_gate_a1/architecture.md#15-gate-a1-review-record), [baseline check](project04_gate_a1/evidence/a1-baseline-verification.txt) |
| [A2](project04_gate_a2/) | Two read-only MCP tools + private bank read adapter | Local | ✅ Done 2026-12-20 | [completion record](project04_gate_a2/README.md#gate-a2-completion-record-tiqs-2026-12-20), [live proof](project04_gate_a2/evidence/a2-live-proof.txt) |
| A3 | Correlated audit telemetry and safe denials | Local | ⏳ Next | |
| A4 | Private ECS Fargate deployment | **AWS** | | |
| B1 | Zero-trust identity architecture | Design | | |
| B2 | OAuth JWT validation + OPA/Rego | Local | | |
| B3 | Private ECS identity enforcement, OPA and TLS | **AWS** + identity provider | | |
| B4 | Adversarial zero-trust validation | **AWS** | | |
| C1 | Multi-agent investigation design | Design | | |
| C2 | CrewAI specialists + Pydantic contracts | Local | | |
| C3 | LangGraph durable lifecycle + human review | Local | | |
| C4 | ECS + LangGraph PostgreSQL checkpoints | **AWS** | | |
| D1 | Correlated evidence contracts | Local | | |
| D2 | Authenticated source collection | Local + AWS read-only | | |
| D3 | Controlled adversarial investigation | Local (+ live) | | |
| D4 | Capstone assessment | Local | | |

## Conventions

- **Order:** strict gate order. A gate is finished, with evidence, before the next starts.
- **AWS:** every deploy is confirmed first, with its cost, and torn down at the end. Gate A4 builds on the Lab 03 Gate 2 stack (`seir-m3-lab03-gate02`, PostgreSQL 16.16).
- **AI models:** the CrewAI paths run in the course's deterministic mode; no model API key is used.
- **Redaction:** account ID, IAM user ID and name, public IP, console header, ARNs containing the account ID, Windows user paths, tokens and secrets are redacted before anything is saved. Unredacted originals are deleted.
- **References:** Markdown links.
