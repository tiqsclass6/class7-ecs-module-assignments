# **SEIR Foundations — Module 3, Lab 03 — Final checklist**

**Student:** T.I.Q.S.   **Region:** `us-east-1` (Gates 02–03)   **Account:** [REDACTED_ACCOUNT_ID]   **Dates:** 2026-12-06 / 2026-12-07 UTC

Each item links to the redacted evidence that proves it. Paths are relative to this file.

---

## **Gate 01: local persistence**

- [x] Docker Compose creates synthetic database and app — [screenshot 01](../../seir_lab03_gate01/docs/images/01-docker-compose-ps.png), [verify.sh PASS](../../seir_lab03_gate01/docs/images/02-verify-sh-pass.png)
- [x] `accounts`, `transfers`, `ledger_entries` created by initial schema — [accounts](../../seir_lab03_gate01/docs/images/03a-sql-accounts.png), [ledger net](../../seir_lab03_gate01/docs/images/03b-sql-ledger-net.png)
- [x] Stable balances after container restart — [API restart persistence](../../seir_lab03_gate01/docs/images/07-api-restart-persistence.png), [final ledger](../../seir_lab03_gate01/docs/images/08-final-ledger-and-cleanup.png)
- [x] Transfers are atomic and idempotent — [transfer + replay](../../seir_lab03_gate01/docs/images/04-sample-transfer-replay.png), [Gate 01 runbook](../../seir_lab03_gate01/docs/RUNBOOK.md)

---

## **Gate 02: RDS + ECS**

- [x] Private and encrypted RDS deployment, valid credential injection — [`03-rds-private-encrypted.txt`](../../seir_lab03_gate02/evidence/03-rds-private-encrypted.txt), [`04-security-groups.txt`](../../seir_lab03_gate02/evidence/04-security-groups.txt), [Gate 02 evidence summary](../../seir_lab03_gate02/evidence/EVIDENCE.md)
- [x] ECS service has 2 tasks, ALB health verified — [`06-verify-aws.txt`](../../seir_lab03_gate02/evidence/06-verify-aws.txt)
- [x] One-off migrations run (not on every app boot) — [`05-migration-task.txt`](../../seir_lab03_gate02/evidence/05-migration-task.txt)
- [x] RDS state survives ECS task replacement — [`07-transfer-and-persistence.txt`](../../seir_lab03_gate02/evidence/07-transfer-and-persistence.txt)
- [x] Costly resources are removed after verification — [`09-cleanup.txt`](../../seir_lab03_gate02/evidence/09-cleanup.txt)

---

## **Gate 03: resilience**

- [x] Concurrent transactions preserve total cents — [`B-stress-and-audit.txt`](../../seir_lab03_gate03/evidence/B-stress-and-audit.txt)
- [x] Same UUID posts once — 1 posted + 11 replays, [`B-stress-and-audit.txt`](../../seir_lab03_gate03/evidence/B-stress-and-audit.txt)
- [x] Insufficient funds rolls back without ledger changes — 409, then the same ID accepted, [`B-stress-and-audit.txt`](../../seir_lab03_gate03/evidence/B-stress-and-audit.txt)
- [x] Local outage produces DB 503, committed data survives restart — [`C-local-outage.txt`](../../seir_lab03_gate03/evidence/C-local-outage.txt)
- [x] No RDS deletion in recovery exercises — plain reboot, no failover, [`D3-rds-reboot.txt`](../../seir_lab03_gate03/evidence/D3-rds-reboot.txt); the stack was deleted only afterwards, in cleanup ([Gate 03 incident report](../../seir_lab03_gate03/evidence/INCIDENT_REPORT.md))

---

## **Gate 04: monitoring agents**

- [x] Dedicated SELECT-only `seir_monitor` DB credentials provisioned — [`04`](04-provision-monitor-role.txt), [`05`](05-verify-readonly.txt), [`07`](07-write-attempts-denied.txt)
- [x] No unauthenticated monitoring HTTP endpoints — no monitor route in the API, `/monitor` etc. 404, monitor container has no port, [`10`](10-graph-no-http-window.txt)
- [x] LangGraph Collector -> Analyst -> Supervisor executes — [`10`](10-graph-no-http-window.txt), [`06`](06-baseline-scan.txt)
- [x] High-value and high-velocity synthetic anomalies reported — [`08a`](08a-high-value-scan.txt), [`08b`](08b-high-velocity-scan.txt)
- [x] Any ledger imbalance escalates to human review — mocked evidence → `ESCALATE_TO_HUMAN`, [`09`](09-critical-rules-mocked.txt), plus unit tests [`03`](03-unit-tests.txt)
- [x] `actions_executed` is empty, always — every scan output, [Monitoring report §4](MONITORING_REPORT.md#4-integrity-and-safety)
- [x] Monitor data is synthetic and findings are not treated as fraud verdicts — [Monitoring report §4](MONITORING_REPORT.md#4-integrity-and-safety)
- [x] Local and (if configured) AWS telemetry collected — local JSON output in [`06`](06-baseline-scan.txt)–[`13`](13-final-audit-and-cleanup.txt); AWS monitor task **not configured** (instructor extension)

### **Instructor completion**

- **Evidence:** this folder ([Monitoring report](MONITORING_REPORT.md)) and the `evidence/` or `docs/images/` folders of Gates 01–03.
- **Account / region:** [REDACTED_ACCOUNT_ID], `us-east-1`. Gate 04 itself used no AWS.
- **Timestamps:** Gate 02 2026-12-07 04:20–04:49 UTC; Gate 03 05:12–05:37 UTC; Gate 04 05:46–05:50 UTC.
- **Screenshots (no secrets):** Gates 02–03 console headers and account-bearing ARNs blacked out, unredacted originals deleted; Gates 01 and 04 terminal screenshots taken on a cleared screen (no prompt, user name, path or password) — Gate 04: [11 screenshots](MONITORING_REPORT.md#6-screenshots).
- **Cleanup:** both AWS stacks and ECR repositories deleted; local containers stopped, volume `seir-m3-lab03_pgdata` retained pending authorization.
- **Unresolved defects:** none blocking — see the notes at the end of the [Monitoring report](MONITORING_REPORT.md#5-instructor-sign-off) (deprecation warning, PostgreSQL `16.10` retired → templates pinned to `16.13`, shared Compose volume).
- Gate 04 executed against a real Docker PostgreSQL database; final validation is the instructor's.
