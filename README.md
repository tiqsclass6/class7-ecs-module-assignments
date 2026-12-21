# **SEIR Foundations — Module 3 / Lab 03 / Gate 04: Read-Only Agentic AI Monitoring with LangGraph and PostgreSQL**

> Add three LangGraph agents that watch the synthetic ledger through a SELECT-only database login. They flag unusual transfers and broken ledger entries, recommend human review, and can never move money.

**![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Lab%2003%20Gate%2004-1F6FEB?style=for-the-badge)**
**![LangGraph](https://img.shields.io/badge/LangGraph-1.0.5-1C3C3C?style=for-the-badge)**
**![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SELECT--only%20monitor-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)**
**![Docker Compose](https://img.shields.io/badge/Docker-Compose%20v2-2496ED?style=for-the-badge&logo=docker&logoColor=white)**
**![Tests](https://img.shields.io/badge/tests-27%2F27%20passed-2EA043?style=for-the-badge)**
**![Actions](https://img.shields.io/badge/actions__executed-%5B%5D-5B4B8A?style=for-the-badge)**
**![Cost](https://img.shields.io/badge/AWS%20cost-%240%20local%20only-2EA043?style=for-the-badge)**

---

## **Lab Overview**

**What the lab does.** LangGraph runs a stateful, three-stage workflow: `EvidenceCollector`, then `AnomalyAnalyst`, then `GuardianSupervisor`. Unlike a dashboard query, separate nodes collect evidence, analyze it against explicit rules, and produce recommendations for a person to review. This version uses deterministic rules without an LLM, so it gives reliable baselines and cannot invent conclusions.

```text
Docker Compose app service (Lab 03)       PostgreSQL 16 + persistent volume
  FastAPI -> COBOL + ledger write API              ^
                                                SELECT only
                                  separate seir_monitor database role
                                                |
                         one-off CLI LangGraph monitoring container
                         EvidenceCollector -> AnomalyAnalyst -> GuardianSupervisor
                                                |
                                JSON output -> instructor / CloudWatch later
                                 No write tools and no network listener
```

- **EvidenceCollector** is the only node that touches the database. It connects as `seir_monitor` with no fallback, sets the transaction read-only with a 5-second statement timeout, and runs five fixed `SELECT` queries.
- **AnomalyAnalyst** has no database or network access. It applies four rules: `HIGH_VALUE_TRANSFER` and `HIGH_VELOCITY_SOURCE` at medium severity, and `UNBALANCED_LEDGER` and `MISSING_LEDGER_ENTRIES` at critical severity.
- **GuardianSupervisor** has no tools. It returns a verdict, `NO_FINDINGS`, `REVIEW_RECOMMENDED`, or `ESCALATE_TO_HUMAN`, plus recommendations for people. `actions_executed` is always `[]`.

**What it builds on.** Gates [01](../seir_lab03_gate01/README.md), [02](../seir_lab03_gate02/README.md), and [03](../seir_lab03_gate03/README.md) built the local ledger, the private RDS deployment, and the resilience tests. This package contains those gates plus the monitoring code.

**Why it matters.** Monitoring an AI agent's access to financial data starts with what the agent cannot do. Here it cannot write, cannot be reached over HTTP, and cannot act on its own findings.

**Scope.** Local monitoring only. Deploying a separate monitor Fargate task to AWS is an instructor extension that was not built or validated. Synthetic data only, and no Jira or GitHub changes were made.

**Course source.** [**SEIR-Foundations `module3/seir_module3_lab03_gate04`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/seir_module3_lab03_gate04).

**Status.** Complete on 2026-12-07. The lab ran twice from a fresh volume with identical results: the text evidence run from 05:46 to 05:50 UTC, and the screenshot run from 05:59 to 06:08 UTC. Every definition-of-done item passed. Instructor sign-off is pending.

---

## **Requirements**

| **Tool**             | Used for                                                                               |
| -------------------- | -------------------------------------------------------------------------------------- |
| **Docker Desktop**   | Docker Compose with the `monitor` profile, the app image, and the unit tests inside it |
| **Git and Git Bash** | Every command in this gate                                                             |
| **curl**             | Synthetic transfers and the no-HTTP-route probes                                       |
| **Python 3**         | Pretty-printing the JSON scan output and generating UUIDs                              |

No AWS account, AWS CLI, or Terraform is needed for Gate 04.

---

## **Project Structure**

```text
seir_lab03_gate04/
├── app/                              Lab 03 application
├── cobol/finance.cbl                 GnuCOBOL calculations
├── db/001_schema.sql                 Ledger schema and synthetic seed accounts
├── docs/
│   ├── RUNBOOK.md                    Windows / Git Bash checklist with expected output
│   └── images/                       Terminal screenshots 01-11
├── evidence/
│   ├── 00-fresh-volume.txt ... 13-final-audit-and-cleanup.txt
│   ├── MONITORING_REPORT.md          Completed monitoring report
│   ├── FINAL_ALL_GATES_CHECKLIST.md  Ticked checklist for Gates 01-04
│   └── capture-transcript.txt        Full output of the screenshot run
├── infra/gate02.yaml                 Gate 02 stack, kept for the AWS extension
├── monitor/
│   ├── graph.py                      LangGraph: three nodes in a straight line
│   ├── reader.py                     EvidenceCollector, the only database access
│   ├── core.py                       AnomalyAnalyst rules and GuardianSupervisor
│   ├── provision.py                  Creates the SELECT-only seir_monitor login
│   ├── verify_permissions.py         Privilege inspection
│   └── cli.py                        One-off CLI entrypoint
├── scripts/
│   ├── gate04_provision_local.sh     Provisions seir_monitor locally
│   ├── gate04_scan_local.sh          Runs one monitoring scan
│   ├── gate04_verify_readonly.sh     Proves the role is read-only
│   ├── gate04_mock_critical.py       Critical rules with mocked evidence
│   ├── gate04_smoke.sh               Gate 04 smoke test
│   └── capture_run.sh                Screenshot run
├── tests/
│   ├── test_gate04_graph.py, test_gate04_reader.py, test_gate04_rules.py
│   └── Gate 01-03 tests
├── compose.yaml                      Local stack with the monitor profile
├── Dockerfile
├── FINAL_ALL_GATES_CHECKLIST.md      Blank checklist
├── FINAL_INCIDENT_REPORT_TEMPLATE.md Blank report
├── README.md                         This file
└── student_readme_gate04.md          Original course README
```

---

## **Steps Used to Complete This Lab**

The full checklist with expected output is in [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

1. **Create two random passwords in `.env`.** `POSTGRES_PASSWORD` for the app and `MONITOR_PASSWORD` of at least 16 characters for the monitor. Use alphanumeric values, never print them, and never commit `.env`.

2. **Start the stack and verify Gates 01 to 03.** The run started from a fresh volume. Result: `db` healthy, `api` up on `127.0.0.1:8080` only, and `verify.sh` PASS.

   ```bash
   cp .env.example .env
   docker compose up --build -d
   bash scripts/verify.sh
   ```

3. **Prove the monitor fails closed.** Run a scan before the monitor login exists. It must refuse to run, not fall back to the app login. Result: exit 2 with `monitor_failure / OperationalError`, and PostgreSQL logged `Role "seir_monitor" does not exist`.

   ```bash
   bash scripts/gate04_scan_local.sh 2>&1 | tail -1
   ```

4. **Run the unit tests inside the app image.** Result: 9/9 Gate 04 tests and 27/27 for all gates.

   ```bash
   docker compose run --rm --no-deps api python -m unittest discover -s tests -p 'test_gate04*.py' -v
   docker compose run --rm --no-deps api python -m unittest discover -s tests -v
   ```

5. **Create the read-only `seir_monitor` login.** The provisioning needs an admin-capable login once. It grants `SELECT` on the three ledger tables only. Result: `role_is_readonly: true`, no superuser, `CREATEROLE`, `CREATEDB`, or `REPLICATION`, and `default_transaction_read_only=on`.

   ```bash
   set -a; . ./.env; set +a
   export ACK_MONITOR_ROLE=yes
   bash scripts/gate04_provision_local.sh
   bash scripts/gate04_verify_readonly.sh
   ```

6. **Attempt writes as `seir_monitor`.** Each attempt ran inside `BEGIN ... ROLLBACK`. With the role default, `INSERT` and `UPDATE` failed in a read-only transaction. With `BEGIN READ WRITE`, they failed with permission denied on `transfers`, `accounts`, and `ledger_entries`.

7. **Run the baseline scan.** Result: `NO_FINDINGS`, `findings: []`, `actions_executed: []`, one transfer scanned.

   ```bash
   bash scripts/gate04_scan_local.sh 2>/dev/null | python3 -m json.tool
   ```

8. **Trigger the two anomaly rules with real synthetic transfers.** A $500.00 transfer raised `HIGH_VALUE_TRANSFER`. Two more $1.00 transfers made four from account 1001, which raised `HIGH_VELOCITY_SOURCE`. Both scans returned `REVIEW_RECOMMENDED` with `ANALYST_REVIEW`. `WINDOW_HOURS=48` worked, and `WINDOW_HOURS=0` was rejected.

   ```bash
   WINDOW_HOURS=48 bash scripts/gate04_scan_local.sh
   ```

9. **Test the critical rules with mocked evidence.** The ledger is never corrupted to test them. Result: `UNBALANCED_LEDGER` and `MISSING_LEDGER_ENTRIES`, verdict `ESCALATE_TO_HUMAN`, recommendation `PAGE_LEDGER_OWNER`.

10. **Prove the graph shape and that there is no monitoring HTTP route.** Result: the nodes run in a straight line, the API paths contain no monitor route, and `/monitor`, `/v1/monitor`, and `/scan` return 404.

11. **Run the final audit and stop the stack.** Result: 0 unbalanced rows, 0 missing ledger entries, 4 transfers, 8 entries, and 150000 cents in total.

    ```bash
    bash scripts/gate03_audit_local.sh
    docker compose --profile monitor down
    ```

12. **Write the reports.** [`evidence/MONITORING_REPORT.md`](evidence/MONITORING_REPORT.md) and [`evidence/FINAL_ALL_GATES_CHECKLIST.md`](evidence/FINAL_ALL_GATES_CHECKLIST.md).

---

## **Artifacts**

### **Definition of done**

| **Item**                                                                            | Result                                                                                                     |
| ----------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| **Three agents run in sequence in LangGraph**                                       | Passed. `EvidenceCollector`, `AnomalyAnalyst`, `GuardianSupervisor` with no branches, loops, or tool nodes |
| **Dedicated monitor login is SELECT-only, and the monitor fails closed without it** | Passed. `role_is_readonly: true`, and exit 2 before provisioning                                           |
| **No public HTTP monitoring route**                                                 | Passed. Monitor probes return 404                                                                          |
| **Four anomaly and integrity rules are tested**                                     | Passed. Two with real transfers, two with mocked evidence                                                  |
| **Supervisor recommends human review and never moves money**                        | Passed. `actions_executed` was `[]` in all 11 scans                                                        |
| **Evidence captured and the all-gates checklist completed**                         | Passed                                                                                                     |

### **Findings from the screenshot run**

| **Run ID**                  | Rule                     | Evidence (synthetic)                             | Severity | Recommendation                                   |
| --------------------------- | ------------------------ | ------------------------------------------------ | -------- | ------------------------------------------------ |
| **`fc644ad5-…` (baseline)** | —                        | 1 transfer scanned, nothing matched              | —        | None, verdict `NO_FINDINGS`                      |
| **`f2276dfb-…`**            | `HIGH_VALUE_TRANSFER`    | Transfer `d9b4833d-…`, 1001 to 1002, 50000 cents | Medium   | `ANALYST_REVIEW`, verdict `REVIEW_RECOMMENDED`   |
| **`ed48f3c0-…`**            | `HIGH_VALUE_TRANSFER`    | Same transfer, 50000 cents                       | Medium   | `ANALYST_REVIEW`                                 |
| **`ed48f3c0-…`**            | `HIGH_VELOCITY_SOURCE`   | Account 1001, 4 transfers in 24 hours            | Medium   | `ANALYST_REVIEW`                                 |
| **`mock-run`**              | `UNBALANCED_LEDGER`      | Mocked transfer, `net_delta_cents` 100           | Critical | `PAGE_LEDGER_OWNER`, verdict `ESCALATE_TO_HUMAN` |
| **`mock-run`**              | `MISSING_LEDGER_ENTRIES` | Mocked transfer with 1 entry                     | Critical | `PAGE_LEDGER_OWNER`                              |

### **Evidence files**

| **Evidence**                         | File                                                                                                                                   |
| ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| **Fresh volume and preflight**       | [`00-fresh-volume.txt`](evidence/00-fresh-volume.txt), [`01-preflight.txt`](evidence/01-preflight.txt)                                 |
| **Fail closed before provisioning**  | [`02-fail-closed-before-provisioning.txt`](evidence/02-fail-closed-before-provisioning.txt)                                            |
| **Unit tests**                       | [`03-unit-tests.txt`](evidence/03-unit-tests.txt)                                                                                      |
| **Provisioning and read-only check** | [`04-provision-monitor-role.txt`](evidence/04-provision-monitor-role.txt), [`05-verify-readonly.txt`](evidence/05-verify-readonly.txt) |
| **Baseline scan**                    | [`06-baseline-scan.txt`](evidence/06-baseline-scan.txt)                                                                                |
| **Write attempts denied**            | [`07-write-attempts-denied.txt`](evidence/07-write-attempts-denied.txt)                                                                |
| **Anomaly scans**                    | [`08a-high-value-scan.txt`](evidence/08a-high-value-scan.txt), [`08b-high-velocity-scan.txt`](evidence/08b-high-velocity-scan.txt)     |
| **Critical rules, mocked**           | [`09-critical-rules-mocked.txt`](evidence/09-critical-rules-mocked.txt)                                                                |
| **Graph shape and no HTTP route**    | [`10-graph-no-http-window.txt`](evidence/10-graph-no-http-window.txt)                                                                  |
| **Final audit and cleanup**          | [`13-final-audit-and-cleanup.txt`](evidence/13-final-audit-and-cleanup.txt)                                                            |
| **Screenshot run transcript**        | [`capture-transcript.txt`](evidence/capture-transcript.txt)                                                                            |

### **Screenshots**

The screen was cleared before each capture, so no prompt, user name, or folder path appears, and no password is ever printed.

#### **01: Preflight, stack healthy and `verify.sh` PASS**

![Preflight: db healthy, api up, verify.sh PASS](docs/images/01-compose-ps-and-verify.png)

#### **02: Monitor fails closed without its login**

![Monitor fails closed before seir_monitor exists: exit 2, role does not exist](docs/images/02-monitor-fails-closed.png)

#### **03: Unit tests 9/9 and 27/27**

![Unit tests: 9/9 Gate 04, 27/27 all gates](docs/images/03-unit-tests.png)

#### **04: SELECT-only `seir_monitor` provisioned**

![seir_monitor provisioned; role_is_readonly True; no superuser or CREATEROLE; read-only default](docs/images/04-provision-and-readonly-check.png)

#### **05: Write attempts denied**

![Write attempts as seir_monitor: read-only transaction error, then permission denied on transfers, accounts, ledger_entries](docs/images/05-write-attempts-denied.png)

#### **06: Baseline scan, `NO_FINDINGS`**

![Baseline scan: NO_FINDINGS, actions_executed empty](docs/images/06-baseline-scan-no-findings.png)

#### **07: High-value finding**

![$500 transfer flagged HIGH_VALUE_TRANSFER](docs/images/07-high-value-finding.png)

#### **08: High-velocity finding**

![Four transfers from 1001 flagged HIGH_VELOCITY_SOURCE](docs/images/08-high-velocity-finding.png)

#### **09: Critical rules escalate to a human**

![Mocked critical rules: UNBALANCED_LEDGER and MISSING_LEDGER_ENTRIES, verdict ESCALATE_TO_HUMAN](docs/images/09-critical-rules-escalate-to-human.png)

#### **10: Graph shape and no HTTP route**

![Graph nodes in sequence, API routes without a monitor route, 404s, window 0 rejected](docs/images/10-graph-and-no-http-route.png)

#### **11: Final audit and cleanup**

![Final audit 0 unbalanced, total 150000, containers stopped, volume kept](docs/images/11-final-audit-and-cleanup.png)

---

## **Teardown**

Gate 04 is local only. No AWS resources were used, and the Gate 02 and Gate 03 stacks had already been deleted.

1. **Stop the containers and keep the volume.** This ran after each run, last at 06:08Z, and no lab containers remained.

   ```bash
   docker compose --profile monitor down
   ```

2. **Delete the volume only when authorized.** `seir-m3-lab03_pgdata` was kept. This permanently erases the synthetic ledger.

   ```bash
   docker compose down -v
   ```

3. **AWS extension cleanup.** If the monitor is ever deployed to AWS, `scripts/cleanup_aws.sh` permanently removes the RDS lab data, with the same confirmations as Gate 02.

---

## **Lessons Learned**

**a. Relevance to the customer.**

- **An agent with read access only.** The monitor can see the ledger but cannot change it. The database itself refused every write, not just the code.
- **Findings are cases, not actions.** Every finding becomes a recommendation for a named person. The supervisor has no tools, so even a critical finding cannot trigger an automatic correction.
- **Suspicious is not fraud.** Both medium findings in this run came from legitimate test transfers. Thresholds flag unusual activity; a person decides what it means.
- **Fail closed.** Without its own login the monitor stops instead of borrowing the application's credentials.

**b. Struggles.**

- **Shared volume and passwords.** Gates 01, 03, and 04 share the `seir-m3-lab03_pgdata` volume, so a volume created with one gate's password rejected another's. The run started from a fresh volume.
- **Old transfers trip the velocity rule.** Leftover transfers from another gate made the first scan show `HIGH_VELOCITY_SOURCE`, which is why a fresh volume or a smaller `WINDOW_HOURS` is needed.
- **LangGraph warnings.** Every run prints a cosmetic `LangChainPendingDeprecationWarning` on stderr, and `2>/dev/null` then hid real errors when a scan failed.
- **Graph drawing.** `draw_ascii()` needs the extra `grandalf` package, so the evidence uses `draw_mermaid()`.

**c. Teardown and savings.** Gate 04 ran entirely on the local machine, so it cost $0 in AWS. Teardown was `docker compose --profile monitor down`, keeping the synthetic volume. The challenge was the shared volume: deleting it would also erase the data the earlier gates' evidence describes, so it is kept until deletion is authorized.

---

## **References**

### **Documentation**

- [**LangGraph**](https://langchain-ai.github.io/langgraph/)
- [**PostgreSQL GRANT**](https://www.postgresql.org/docs/16/sql-grant.html)
- [**PostgreSQL `default_transaction_read_only`**](https://www.postgresql.org/docs/16/runtime-config-client.html#GUC-DEFAULT-TRANSACTION-READ-ONLY)
- [**PostgreSQL SET TRANSACTION**](https://www.postgresql.org/docs/16/sql-set-transaction.html)
- [**Docker Compose profiles**](https://docs.docker.com/compose/how-tos/profiles/)

### **GitHub repositories**

- [**BalericaAI/SEIR-Foundations `module3/seir_module3_lab03_gate04`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/seir_module3_lab03_gate04): course starter package.

---

## **Troubleshooting**

### **a. Programs that failed during the lab**

| **Symptom**                                                                           | Cause and fix                                                                                                                       |
| ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| **Scan prints `monitor_failure` / `OperationalError`**                                | `seir_monitor` does not exist yet, or its password differs from `.env`. Run the provisioning step again, which updates the password |
| **Scan output empty with `2>/dev/null`**                                              | The error went to stderr. Rerun without `2>/dev/null`                                                                               |
| **`ImportError: Install grandalf`**                                                   | `draw_ascii()` was called. Use `draw_mermaid()`                                                                                     |
| **`/db/ready` 503 right after `up`, `password authentication failed` for `seir_app`** | The shared volume was created with another gate's password                                                                          |
| **Transfer returns 409**                                                              | Insufficient funds or a reused UUID with a different amount. Check balances and use fresh UUIDs                                     |

### **b. Misconfiguration and version differences**

| **Symptom**                                           | Cause and fix                                                                                                    |
| ----------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| **`MONITOR_PASSWORD must be at least 16 characters`** | Regenerate `.env`, then provision again                                                                          |
| **`Export MONITOR_PASSWORD from .env`**               | The provisioning script ran without loading `.env`. Use `set -a; . ./.env; set +a` first                         |
| **`role_is_readonly: false`**                         | The grants are wrong. Stop the lab and fix the PostgreSQL grants before continuing                               |
| **First scan already shows `HIGH_VELOCITY_SOURCE`**   | Old transfers from another gate are in the volume. Use a fresh volume with approval, or a smaller `WINDOW_HOURS` |
| **Special characters in passwords**                   | The app DSN is URL-based. Use alphanumeric passwords or URL-encode them                                          |

### **c. Commands used to troubleshoot**

| **Purpose**                      | Command                                                                                                                                    |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| **Why the monitor login failed** | `docker compose logs db --no-log-prefix \| grep seir_monitor`                                                                              |
| **Monitor privileges**           | `bash scripts/gate04_verify_readonly.sh`                                                                                                   |
| **Raw scan output with errors**  | `bash scripts/gate04_scan_local.sh`                                                                                                        |
| **Graph shape**                  | `docker compose run --rm --no-deps api python -c "from monitor.graph import build_graph; print(build_graph().get_graph().draw_mermaid())"` |
| **API routes**                   | `curl -fsS http://127.0.0.1:8080/openapi.json`                                                                                             |
| **Ledger integrity**             | `bash scripts/gate03_audit_local.sh`                                                                                                       |

---

## **Author and Contributors**

| **Role**           | **Name**                                       |
| ------------------ | ---------------------------------------------- |
| **Author**         | T.I.Q.S.                                       |
| **Group Leader**   | John Sweeney                                   |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack       |
| **Cloud Platform** | Local Docker                                   |
| **Lab**            | Module 3 / Lab 03 / Gate 04                    |
| **Project**        | Read-only agentic AI monitoring with LangGraph |
| **Version**        | 1.0                                            |
| **Last Updated**   | December 20, 2026                              |

**Contributors:**

- **T.I.Q.S.:** provisioning, scans, write-denial tests, screenshots, the monitoring report, the all-gates checklist, and this record.
- **SEIR Foundations instructors:** lab design, starter package, and acceptance criteria. Instructor sign-off is pending.
