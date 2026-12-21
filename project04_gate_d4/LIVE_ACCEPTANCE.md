# **Live acceptance register — instructor verification only**

Status values: **PENDING**, **OBSERVED**, **FAILED**, **NOT_APPLICABLE** with rationale. The 2026-12-20 live run collected signed CloudWatch events and the D3 checker returned PASS. That PASS is a narrow trace checklist. It does not prove cloud origin, complete delivery, authenticated reviewer identity, or compliance. A later C4 follow-up ran live CrewAI on a separate incident. A subsequent C4 run verified signed denial events before specialist analysis. Those runs did not replace the assessed trace and did not change the D4 verdict.

| **Required proof**                 | Status   | Independent observation to preserve                                                                                                                                             |
| ---------------------------------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **B3 IdP auth**                    | OBSERVED | This run minted a classroom issuer token. Smoke rejected missing, wrong-audience, expired, and forged tokens.                                                                   |
| **OPA and MCP denial**             | OBSERVED | Account 9999 returned 403 and account 1001 returned 200. Signed OPA deny and MCP block events matched the deny correlation.                                                     |
| **MCP original path retired**      | OBSERVED | A4 MCP desired and running count was rechecked at 0 after the live run.                                                                                                         |
| **Source instrumentation**         | OBSERVED | Six source keys were enrolled. The gateway signs the OPA decision; the OPA container does not hold that key.                                                                    |
| **AWS CloudWatch trace**           | OBSERVED | D2 collection returned 7 signed events, empty quarantine, and checker PASS for the deny correlation.                                                                            |
| **Transport TLS**                  | OBSERVED | Positive smoke rejected the public CA and accepted the classroom CA. Certificates were rotated and now expire 2026-12-28 04:39 GMT.                                             |
| **CrewAI findings**                | OBSERVED | The assessed live incident used the deterministic specialist path. A later C4 run verified signed denial events, returned `engine=crewai`, and wrote a signed specialist event. |
| **LangGraph ECS recovery**         | OBSERVED | Start, inspect, resume, and later inspect used distinct ECS tasks and the same incident thread.                                                                                 |
| **Human review identity**          | PENDING  | C4 resume verified classroom subject `classroom-reviewer`. That subject is not an instructor principal, and instructor signoff is still absent.                                 |
| **Ledger unchanged**               | OBSERVED | Before and after digests matched. Reader privileges remained SELECT. Balances were not printed.                                                                                 |
| **Financial privilege boundaries** | OBSERVED | Reader grants stayed SELECT-only. A C4 task probe to the ledger port failed with TimeoutError.                                                                                  |
| **Independent evidence anchor**    | OBSERVED | The manifest digest was retained in a separate log group and this record. That store is not immutable.                                                                          |

---

## **Signoff requirements**

Reviewer signs only after reviewing artifacts outside this report, with tested provenance. The report builder cannot upgrade an artifact to automatic compliance PASS. Student artifacts were submitted, and the builder returned `EXTERNAL_REVIEW_REQUIRED`. That status is not instructor signoff. Human review identity remains **PENDING**. The later C4 resume verified a classroom reviewer subject and did not replace instructor signoff. Do not manufacture replacement logs.
