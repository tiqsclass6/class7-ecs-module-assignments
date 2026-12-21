# **SEIR Foundations — Module 3 Lab 03 — Gate 04 Monitoring Report**

**Student:** T.I.Q.S.   **Date:** 2026-12-07 (first run 05:46–05:50 UTC; screenshot run 05:59–06:08 UTC)   **Environment:** local Docker Compose only (Windows 11, Git Bash, Docker Desktop). No AWS resources were used in Gate 04, and no Jira or GitHub changes were made. All data is synthetic.

The lab was run twice from a fresh volume, with identical results. The first run produced the text evidence in this folder ([`00`](00-fresh-volume.txt)–[`13`](13-final-audit-and-cleanup.txt)). The second run used `scripts/capture_run.sh` to take the [screenshots](#6-screenshots), and its full output is in [`capture-transcript.txt`](capture-transcript.txt). The findings table uses the run IDs from the screenshot run, so they match the images.

---

## **1. Baseline evidence**

- **Docker Compose service state:** started from a fresh volume (Gate 03's leftover volume deleted first, [`00`](00-fresh-volume.txt)). `db` **healthy**, `api` **Up** on `127.0.0.1:8080` only; `verify.sh` **PASS** (balances 998.75 / 501.25, total 1500.00) — [`01-preflight.txt`](01-preflight.txt). Unit tests: **9/9** Gate 04 tests and **27/27** for all gates passed inside the app image — [`03-unit-tests.txt`](03-unit-tests.txt).
- **Selected PostgreSQL DB user:** `seir_monitor`, a separate login created by `gate04_provision_local.sh` with its own `MONITOR_PASSWORD` (48 random characters in the gitignored `.env`, never printed). The application login `seir_app` is never used by the monitor; `reader.py` refuses any other user name. Before the login existed the monitor **failed closed** — exit 2, `monitor_failure / OperationalError`, PostgreSQL logged `Role "seir_monitor" does not exist` — and did not fall back to the app credentials ([`02`](02-fail-closed-before-provisioning.txt)).
- **Read-only privilege verification:** `gate04_verify_readonly.sh` → **`role_is_readonly: true`**; `SELECT=true`, `INSERT/UPDATE/DELETE=false` on `accounts`, `transfers` and `ledger_entries` ([`05`](05-verify-readonly.txt)). Role attributes: not superuser, no CREATEROLE/CREATEDB/REPLICATION, `default_transaction_read_only=on`; table grants are `SELECT` only ([`04`](04-provision-monitor-role.txt)).
- **Number of transfers scanned:** baseline scan **1** (the `verify.sh` transfer) → `NO_FINDINGS` ([`06`](06-baseline-scan.txt)); after the alert exercises **4** in both the 24-hour and 48-hour windows.

---

## **2. Agent workflow**

The compiled LangGraph is `__start__ → EvidenceCollector → AnomalyAnalyst → GuardianSupervisor → __end__`, with no branches, loops or tool nodes ([`10`](10-graph-no-http-window.txt)). It runs as a one-off CLI container (`compose` profile `monitor`, no published port, `read_only: true`, `no-new-privileges`) and prints one JSON object.

```mermaid
graph LR
  S([start]) --> C[EvidenceCollector] --> A[AnomalyAnalyst] --> G[GuardianSupervisor] --> E([end])
```

- **EvidenceCollector** (`monitor/reader.py`): the **only** node that touches the database. It connects as `seir_monitor` (no fallback), opens a transaction, runs `SET TRANSACTION READ ONLY` and a 5-second `statement_timeout`, and runs five fixed `SELECT` queries with a bound parameter for the window (1–168 hours): transfer count, transfers ≥ $500, sources with ≥ 4 transfers, transfers whose ledger entries do not sum to 0, transfers without exactly 2 entries. Each result is capped at 100 rows. It can read `accounts`, `transfers` and `ledger_entries` only.
- **AnomalyAnalyst** (`monitor/core.analyze`): no database or network access. It applies four deterministic rules to the collected rows — `HIGH_VALUE_TRANSFER` and `HIGH_VELOCITY_SOURCE` (severity *medium*), `UNBALANCED_LEDGER` and `MISSING_LEDGER_ENTRIES` (severity *critical*) — and records the evidence for each finding. No LLM, so no fabricated conclusions.
- **GuardianSupervisor** (`monitor/core.supervisor`): no database or network access. It turns findings into a verdict (`NO_FINDINGS`, `REVIEW_RECOMMENDED`, or `ESCALATE_TO_HUMAN` if anything is critical) and **recommendations for people** (`ANALYST_REVIEW`, `PAGE_LEDGER_OWNER` — "do not auto-correct balances"). It has no tools, so it cannot execute anything; `actions_executed` is always `[]`.

---

## **3. Findings**

| **Run ID**                                            | Rule                     | Evidence (synthetic only)                                                           | Severity | Recommendation                                        |
| ----------------------------------------------------- | ------------------------ | ----------------------------------------------------------------------------------- | -------- | ----------------------------------------------------- |
| **`fc644ad5-451d-4dc7-aec5-3ac13c4f2412` (baseline)** | —                        | 1 transfer scanned (the `verify.sh` transfer), nothing matched                      | —        | none — verdict `NO_FINDINGS`                          |
| **`f2276dfb-2efd-4ef0-a412-cb88b0938606`**            | `HIGH_VALUE_TRANSFER`    | transfer `d9b4833d-ec88-42a1-ab75-bb056418ee9d`, 1001 → 1002, `amount_cents` 50000  | medium   | `ANALYST_REVIEW` — verdict `REVIEW_RECOMMENDED`       |
| **`ed48f3c0-7727-4b85-8155-bf0704b4e2a4`**            | `HIGH_VALUE_TRANSFER`    | same transfer, 50000 cents                                                          | medium   | `ANALYST_REVIEW` — `REVIEW_RECOMMENDED`               |
| **`ed48f3c0-7727-4b85-8155-bf0704b4e2a4`**            | `HIGH_VELOCITY_SOURCE`   | account 1001, `transfer_count` 4 in 24 h ($1.25 `verify.sh`, $500.00, $1.00, $1.00) | medium   | `ANALYST_REVIEW` — `REVIEW_RECOMMENDED`               |
| **`mock-run` (mocked evidence, no DB)**               | `UNBALANCED_LEDGER`      | transfer `…000a`, `net_delta_cents` 100, 2 entries                                  | critical | `PAGE_LEDGER_OWNER` — verdict **`ESCALATE_TO_HUMAN`** |
| **`mock-run` (mocked evidence, no DB)**               | `MISSING_LEDGER_ENTRIES` | transfer `…000b`, 1 entry                                                           | critical | `PAGE_LEDGER_OWNER` — `ESCALATE_TO_HUMAN`             |

Evidence: [`capture-transcript.txt`](capture-transcript.txt) sections 6–9 and screenshots 06–09. The first run gave the same findings with run IDs `37f4e70f…` (baseline), `49c50716…` (high value, transfer `c34e4f47…`), `7cc7e74e…` (both rules) and a final scan `c3c7bb97…` ([`06`](06-baseline-scan.txt), [`08a`](08a-high-value-scan.txt), [`08b`](08b-high-velocity-scan.txt), [`09`](09-critical-rules-mocked.txt), [`13`](13-final-audit-and-cleanup.txt)). The critical rules were exercised with **mocked** evidence passed to the same `analyze()`/`supervisor()` code, as the README requires — the real ledger was never altered to provoke them; the unit tests `test_invariant_escalates` and `test_missing_entry_escalates` cover the same path. A 48-hour window gave the same two medium findings; `WINDOW_HOURS=0` was rejected (`--window-hours must be 1..168`, exit 2).

---

## **4. Integrity and safety**

- **Verify `actions_executed` is empty:** `[]` in every scan output of both runs (11 in total), including the escalation case. The code builds it as a literal empty list; no node has a tool that could fill it (`test_report_never_executes_actions`, `test_nodes_execute_and_never_mutate` pass).
- **Show role cannot INSERT/UPDATE/DELETE:** proven two ways. (1) Privilege inspection: `role_is_readonly: true` ([`05`](05-verify-readonly.txt)). (2) Real attempts as `seir_monitor`, each inside `BEGIN … ROLLBACK` ([`07`](07-write-attempts-denied.txt)): with the role default, `INSERT` and `UPDATE` fail with *cannot execute … in a read-only transaction*; after explicitly asking for `BEGIN READ WRITE`, `INSERT` into `transfers`, `UPDATE accounts`, `DELETE FROM ledger_entries` and `TRUNCATE` all fail with *permission denied for table …*. Reads still work. Final audit: 4 transfers, 8 entries, **0 unbalanced, 0 missing, total 150000 cents** ([`13`](13-final-audit-and-cleanup.txt)).
- **Explain why suspicious activity alone does not prove fraud:** the rules are thresholds, not judgments. A $500 transfer or four transfers in a day is unusual only relative to an arbitrary classroom setting; the monitor knows nothing about who authorized the transfer, why, or what is normal for that customer. In this run both medium findings were caused by legitimate activity — my own test transfers and the `verify.sh` check — which is exactly what a false positive looks like. Fraud is a conclusion about intent that needs context, corroborating evidence and a human investigation; the monitor's output is a prompt to look, which is why its verdict is `REVIEW_RECOMMENDED` and its own text says "before drawing conclusions". The critical rules are different: an unbalanced or incomplete ledger is a **data-integrity** failure (a bug or a tampered row), which is why it pages the ledger owner rather than an analyst.
- **How would you preserve human approval and case audit history?** Keep the monitor read-only and make every finding a case, not an action: ship the JSON to CloudWatch Logs with a retention policy (or an append-only case table owned by a different role), keyed by `run_id` and the transfer/account IDs, so the evidence each decision was based on is reproducible. A named analyst records the disposition (false positive / needs follow-up) with who and when; any correction is a **new** reversing transfer posted through the normal API with its own `transfer_id`, approved by a second person — never an `UPDATE` to balances or ledger rows. The monitor's credentials can't approve or execute anything, so the system cannot approve its own recommendations, and an LLM summary (if added later) stays behind the same human-review boundary.

---

## **5. Instructor sign-off**

Student-verified; awaiting instructor confirmation.

- [x] No real customer data used — only the two seeded synthetic accounts (1001, 1002) and synthetic transfers
- [x] All evidence collected without exposing credentials — `.env` is gitignored, passwords never printed; evidence contains no AWS identity (Gate 04 used no AWS)
- [x] Tests pass — 9/9 Gate 04, 27/27 all gates ([`03`](03-unit-tests.txt))
- [x] Local containers stopped and RDS lab cleaned up where authorized — `docker compose --profile monitor down` after each run (last at 06:08Z), no lab containers remain ([screenshot 11](../docs/images/11-final-audit-and-cleanup.png)); volume `seir-m3-lab03_pgdata` **retained** (delete with `docker compose down -v` only when authorized). No RDS in Gate 04; the Gate 02 and Gate 03 stacks were already deleted ([Gate 02 cleanup](../../seir_lab03_gate02/evidence/09-cleanup.txt), [Gate 03 cleanup](../../seir_lab03_gate03/evidence/D5-aws-cleanup.txt))

**Notes / unresolved items (none blocking):** LangGraph prints a `LangChainPendingDeprecationWarning` on stderr on each run (cosmetic; JSON on stdout is unaffected). `HIGH_VELOCITY_SOURCE` counts every transfer from a source, so lab checks such as `verify.sh` contribute to it. Gate 01, 03 and 04 share the Compose volume `seir-m3-lab03_pgdata`, so a volume created by one gate's `.env` password rejects another gate's password. The AWS monitor task (inbound-closed ECS RunTask, its own secret and `seir_monitor` login, JSON to CloudWatch) is an instructor extension and was not built.

---

## **6. Screenshots**

Taken with `scripts/capture_run.sh`; the screen was cleared before each one, so no prompt, user name or folder path appears, and no password is ever printed.

### **01 — Preflight: stack healthy, verify.sh PASS**
![Preflight: db healthy, api up, verify.sh PASS](../docs/images/01-compose-ps-and-verify.png)

### **02 — Monitor fails closed without its login**
![Monitor fails closed before seir_monitor exists: exit 2, role does not exist](../docs/images/02-monitor-fails-closed.png)

### **03 — Unit tests 9/9 and 27/27**
![Unit tests: 9/9 Gate 04, 27/27 all gates](../docs/images/03-unit-tests.png)

### **04 — SELECT-only seir_monitor provisioned**
![seir_monitor provisioned; role_is_readonly True; no superuser or CREATEROLE; read-only default](../docs/images/04-provision-and-readonly-check.png)

### **05 — Write attempts denied**
![Write attempts as seir_monitor: read-only transaction error, then permission denied on transfers, accounts, ledger_entries](../docs/images/05-write-attempts-denied.png)

### **06 — Baseline scan: NO_FINDINGS**
![Baseline scan: NO_FINDINGS, actions_executed empty](../docs/images/06-baseline-scan-no-findings.png)

### **07 — HIGH_VALUE_TRANSFER**
![$500 transfer flagged HIGH_VALUE_TRANSFER, REVIEW_RECOMMENDED](../docs/images/07-high-value-finding.png)

### **08 — HIGH_VELOCITY_SOURCE**
![Four transfers from 1001 flagged HIGH_VELOCITY_SOURCE](../docs/images/08-high-velocity-finding.png)

### **09 — Critical rules escalate to a human (mocked evidence)**
![Mocked imbalance and missing entry escalate to a human with PAGE_LEDGER_OWNER](../docs/images/09-critical-rules-escalate-to-human.png)

### **10 — Graph shape and no monitoring HTTP route**
![Three LangGraph nodes in sequence, no monitor API route, 404s, no monitor port, window 0 rejected](../docs/images/10-graph-and-no-http-route.png)

### **11 — Final audit and local cleanup**
![Final audit: 0 unbalanced rows, 0 missing, total 150000; containers stopped, volume kept](../docs/images/11-final-audit-and-cleanup.png)
