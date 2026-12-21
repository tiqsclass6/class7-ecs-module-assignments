# **SEIR Foundations — Module 3 / Lab 03 / Gate 03: Concurrent Transactions, Failure Injection, and Durable Recovery**

> Hit the synthetic ledger with concurrent and duplicate transfers, stop the local database, and reboot the RDS instance, then prove that no committed transfer was lost, none was half-posted, and the total of all balances never changed.

**![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Lab%2003%20Gate%2003-1F6FEB?style=for-the-badge)**
**![PostgreSQL](https://img.shields.io/badge/PostgreSQL-FOR%20NO%20KEY%20UPDATE-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)**
**![Amazon RDS](https://img.shields.io/badge/Amazon%20RDS-reboot%2C%20no%20failover-527FFF?style=for-the-badge&logo=amazonrds&logoColor=white)**
**![AWS ECS Fargate](https://img.shields.io/badge/AWS-ECS%20Fargate-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![Integrity](https://img.shields.io/badge/ledger-0%20unbalanced%20rows-2EA043?style=for-the-badge)**
**![Teardown](https://img.shields.io/badge/AWS%20teardown-verified-2EA043?style=for-the-badge)**

---

## **Lab Overview**

**What the lab does.** This folder is the complete Gate 02 application plus the Gate 03 additions. Parts A to C run locally against Docker Compose. Part D redeploys the Gate 02 stack and reboots its Single-AZ RDS instance. Part E audits the ledger and writes the incident report. The lab deliberately changes balances, so it must use a disposable student sandbox, never a shared or production database.

**What it builds on.** [Gate 01](../seir_lab03_gate01/README.md) introduced the local ledger, and [Gate 02](../seir_lab03_gate02/README.md) moved it to private RDS behind ECS and an ALB.

**Why it matters.** A ledger has to stay correct under concurrent requests, client retries, and database interruptions. This gate measures what customers would see during an outage and proves that committed money survives it.

**Learning objectives.**

1. Distinguish FastAPI liveness, COBOL readiness, and PostgreSQL readiness.
2. Run simultaneous transfers in opposite directions under PostgreSQL `FOR NO KEY UPDATE` row locks. Plain `FOR UPDATE` would deadlock against the foreign-key `KEY SHARE` locks taken by the transfers insert, as the Gate 01 README explains.
3. Prove that 12 requests with one UUID create only one transfer, and that conflicting retries return 409.
4. Prove that an insufficient-funds rejection rolls back the transfer insert.
5. Show that account state persists through a local database interruption and restore.
6. Audit every posted transfer for two offsetting ledger entries and zero net change.
7. Observe a Single-AZ RDS reboot in the isolated Gate 02 stack, with instructor approval.

**Course source.** [**SEIR-Foundations `module3/seir_module3_lab03_gate03`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/seir_module3_lab03_gate03).

**Status.** Complete on 2026-12-07 between 05:13 and 05:35 UTC in `us-east-1`. Both interruptions caused short windows of HTTP 503 on database-backed endpoints only. No committed transfer was lost or half-posted, and the total of all balances stayed 150000 cents. The filled-in report is [`evidence/INCIDENT_REPORT.md`](evidence/INCIDENT_REPORT.md). `infra/gate02.yaml` now pins PostgreSQL 16.16. The evidence run used 16.13.

---

## **Requirements**

| **Tool**             | Used for                                                                                        |
| -------------------- | ----------------------------------------------------------------------------------------------- |
| **Docker Desktop**   | Docker Compose for Parts A to C, the image build, and the unit tests in a Python 3.12 container |
| **AWS account**      | Part D only: a dedicated sandbox for a disposable Gate 02 stack                                 |
| **AWS CLI v2**       | Part D deploy, migration, reboot, observation, and cleanup                                      |
| **AWS Console**      | Part D screenshots: RDS events, target group, CloudWatch, ECS events, and cleanup               |
| **CloudFormation**   | `infra/gate02.yaml`, the Gate 02 stack redeployed from this folder                              |
| **Python 3**         | `scripts/gate03_stress.py` concurrency test                                                     |
| **Git and Git Bash** | Every command in this gate                                                                      |
| **curl**             | Health and transfer checks during the outages                                                   |

No Terraform is used.

---

## **Project Structure**

```text
seir_lab03_gate03/
├── app/                          Gate 02 application (main, ledger, migrate)
├── cobol/finance.cbl             GnuCOBOL calculations
├── db/001_schema.sql             Ledger schema and synthetic seed accounts
├── docs/
│   ├── RUNBOOK.md                Windows / Git Bash checklist for Parts A-E
│   └── images/                   Redacted screenshots D1-D5
├── evidence/
│   ├── 00-identity.txt, A-preflight.txt ... E-final-audit-and-local-cleanup.txt
│   └── INCIDENT_REPORT.md        Completed incident report
├── infra/gate02.yaml             Gate 02 stack, PostgreSQL 16.16
├── scripts/
│   ├── gate03_stress.py          Concurrency and idempotency test
│   ├── gate03_audit.sql          Unbalanced and missing ledger queries
│   ├── gate03_audit_local.sh     Runs the audit against local Compose
│   ├── gate03_outage_local.sh    Stops and restarts only the Compose db
│   ├── gate03_rds_reboot.sh      Guarded RDS reboot, no failover
│   ├── deploy.sh, migrate.sh, verify_aws.sh, cleanup_aws.sh   Gate 02 scripts
│   └── verify.sh                 Local smoke test
├── tests/
│   └── test_gate03_contract.py   Gate 03 contract tests, plus the Gate 01-02 tests
├── compose.yaml                  Local stack
├── Dockerfile
├── INCIDENT_REPORT_TEMPLATE.md   Blank report
├── README.md                     This file
└── student_readme_gate03.md      Original course README
```

---

## **Steps Used to Complete This Lab**

The full checklist with expected output is in [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

1. **Part A, preflight.** Create `.env`, run the unit tests, start the stack, and verify. Result: 18 unit tests passed, and the baseline was 99875 and 50125 cents after one $1.25 `verify.sh` transfer.

   ```bash
   cp .env.example .env
   docker compose up --build -d
   docker compose ps
   bash scripts/verify.sh
   ```

2. **Part B, concurrency and idempotency.** The script checks outcomes only after every request finishes. It is not a benchmark.

   ```bash
   python3 scripts/gate03_stress.py --base http://127.0.0.1:8080 --workers 8 --ack-synthetic
   bash scripts/gate03_audit_local.sh
   ```

   Result: 20 opposing $1.00 transfers all posted. 12 simultaneous requests with one UUID gave 1 posting and 11 replays. A reused UUID with a different amount returned 409, and an insufficient-funds request returned 409 and left no transfer row. The audit found 23 transfers, 46 ledger entries, 0 unbalanced rows, and a total of 150000 cents.

3. **Part C, local database outage.** The script stops only the Compose `db` service and restarts it on the same volume. An EXIT trap restarts the database if the script fails. Result: during the 9-second outage `/health` and `/ready` stayed 200 while `/db/ready` returned 503, and balances were unchanged afterwards.

   ```bash
   ACK_LOCAL_OUTAGE=yes bash scripts/gate03_outage_local.sh
   ```

4. **Part C, controlled observation.** With the database held down for 13 seconds, COBOL `/v1/interest` still returned 200, while account reads and a new transfer returned 503 `database unavailable`. Retrying that transfer's UUID after recovery posted it once, which proves the outage request committed nothing.

5. **Part D, redeploy the Gate 02 stack from this folder** and take the AWS baseline. Result: `verify_aws.sh` PASS, 2 running tasks, 2 healthy targets.

   ```bash
   bash scripts/deploy.sh
   bash scripts/migrate.sh
   bash scripts/verify_aws.sh
   ```

6. **Part D, reboot RDS.** This is a plain reboot, not a forced failover, because the instance is Single-AZ. Do not stop RDS for this exercise.

   ```bash
   export CONFIRM_ACCOUNT_ID="YOUR_12_DIGIT_AWS_ACCOUNT_ID"
   export CONFIRM_DB_IDENTIFIER="EXACT_DatabaseId_STACK_OUTPUT"
   ACK_RDS_REBOOT=yes bash scripts/gate03_rds_reboot.sh
   ```

   Result: RDS went `available`, `rebooting`, `available` in about 60 seconds. The database was unreachable for about 13 seconds. `/db/ready` returned 503 at 05:23:53Z and 200 from 7 seconds later. `/health`, `/ready`, both ALB targets, and both ECS tasks stayed healthy throughout. A $1.00 transfer during the outage returned 503, and the same UUID posted once after recovery.

7. **Part D, screenshots and AWS cleanup.** See [Teardown](#teardown).

8. **Part E, final audit and local cleanup.** Result: 24 transfers, 48 ledger entries, 0 unbalanced rows, 0 missing ledger entries, and 150000 cents in total.

9. **Write the incident report and redact it.** [`evidence/INCIDENT_REPORT.md`](evidence/INCIDENT_REPORT.md) records the baselines, concurrency results, HTTP codes during each interruption, database status transitions, final balances, the zero-row audit, and why committed state survives restarts.

---

## **Artifacts**

| **Evidence**                     | File                                                                                  | Result                                                                          |
| -------------------------------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| **Identity**                     | [`00-identity.txt`](evidence/00-identity.txt)                                         | Sandbox account, `us-east-1`                                                    |
| **Part A preflight**             | [`A-preflight.txt`](evidence/A-preflight.txt)                                         | 18 unit tests passed, local stack verified                                      |
| **Part B concurrency and audit** | [`B-stress-and-audit.txt`](evidence/B-stress-and-audit.txt)                           | 20/20 posted, 1 posting and 11 replays, both 409 checks, 0 unbalanced rows      |
| **Part C local outage**          | [`C-local-outage.txt`](evidence/C-local-outage.txt)                                   | `/db/ready` 503 for about 9 seconds, balances unchanged                         |
| **Part D deploy and migrate**    | [`D1-deploy-and-migrate.txt`](evidence/D1-deploy-and-migrate.txt)                     | Stack deployed 05:13:07Z, schema migrated                                       |
| **Part D AWS baseline**          | [`D2-aws-baseline.txt`](evidence/D2-aws-baseline.txt)                                 | `verify_aws.sh` PASS                                                            |
| **Part D RDS reboot**            | [`D3-rds-reboot.txt`](evidence/D3-rds-reboot.txt)                                     | About 13 seconds unreachable, fully recovered at t+74 seconds, no task replaced |
| **Part D AWS cleanup**           | [`D5-aws-cleanup.txt`](evidence/D5-aws-cleanup.txt)                                   | Stack and ECR repository deleted                                                |
| **Part E final audit**           | [`E-final-audit-and-local-cleanup.txt`](evidence/E-final-audit-and-local-cleanup.txt) | 24 transfers, 48 entries, 0 unbalanced, total 150000                            |
| **Incident report**              | [`INCIDENT_REPORT.md`](evidence/INCIDENT_REPORT.md)                                   | Completed                                                                       |

### **Integrity at the end**

| **Check**                       | Local                        | AWS                                                                          |
| ------------------------------- | ---------------------------- | ---------------------------------------------------------------------------- |
| **Sum of balances**             | 150000 cents (99750 + 50250) | 150000 cents (99775 + 50225)                                                 |
| **Ledger entries per transfer** | 2 for all 24 transfers       | Not queried directly, because RDS is private. API conservation checks passed |
| **Unbalanced transfer query**   | 0 rows                       | —                                                                            |
| **Missing ledger query**        | 0                            | —                                                                            |

### **Screenshots**

#### **D1: RDS events, shutdown then restarted**

![RDS Recent events: DB instance shutdown then restarted](docs/images/D1-rds-events-shutdown-restarted.png)

#### **D2: Target group healthy through the reboot**

![Target group: 2 healthy, 0 unhealthy after the reboot](docs/images/D2-target-group-healthy-through-reboot.png)

#### **D3: CloudWatch 503s during the reboot**

![CloudWatch log lines with 503 Service Unavailable during the RDS reboot](docs/images/D3-cloudwatch-503-during-reboot.png)

#### **D4: ECS service events, no task replacement**

![ECS service events: steady state, no task replacement during the reboot](docs/images/D4-ecs-service-no-task-replacement.png)

#### **D5: Cleanup, stack `DELETE_COMPLETE`**

![CloudFormation deleted stacks: seir-m3-lab03-gate02 DELETE_COMPLETE](docs/images/D5-cleanup-stack-delete-complete.png)

---

## **Teardown**

1. **Delete the AWS stack.** This permanently deletes RDS and the synthetic ledger, along with the NAT gateway, ALB, ECS, VPC, secret, and ECR repository. Use it only with instructor approval.

   ```bash
   export ACK_PERMANENT_DELETE=yes
   export CONFIRM_ACCOUNT_ID='YOUR_12_DIGIT_ACCOUNT_ID'
   bash scripts/cleanup_aws.sh 2>&1 | tee evidence/D5-aws-cleanup.txt
   ```

2. **Stop the local stack and keep the volume.** This was done at 05:27Z. The volume `seir-m3-lab03_pgdata` was kept with 24 transfers and balances of 99750 and 50250 cents, because Gates 01, 03, and 04 share it.

   ```bash
   docker compose down
   ```

3. **Delete the local volume only with approval.** `docker compose down -v` permanently deletes the local synthetic balances.

---

## **Lessons Learned**

**a. Relevance to the customer.**

- **Retries never double charge.** Twelve simultaneous requests with one UUID moved money exactly once, and a retry after an outage posted the original request once.
- **Outages fail closed.** While the database was down, ledger endpoints returned `database unavailable` and never a partial result, while COBOL calculations kept working.
- **Committed means durable.** PostgreSQL writes each commit to its write-ahead log on durable storage before acknowledging it, so neither a container stop nor an RDS reboot lost a transfer.
- **The load balancer can hide a database outage.** The ALB checks `/ready`, which covers COBOL only, so both targets stayed healthy while writes failed. A unified readiness check is a design trade-off for later.

**b. Struggles.**

- **Shared local volume.** Gates 01, 03, and 04 share the `seir-m3-lab03_pgdata` volume, so `.env` had to reuse the Gate 01 password, or the database refused the login.
- **Catching a short outage.** The real RDS downtime was only about 13 seconds, so the observer had to poll every 7 seconds to catch a 503.
- **Retired engine version.** The template's original PostgreSQL 16.10 is no longer offered, so it was pinned to 16.13 for the run, and later to 16.16.
- **Tests on Windows.** Windows Python failed with `ModuleNotFoundError`, so the unit tests ran in Docker.

**c. Teardown and savings.** The Gate 02 stack was redeployed at 05:13Z only for the RDS reboot and deleted right after the evidence was captured, about 22 minutes later. That kept the NAT gateway, ALB, RDS, and Fargate charges to a fraction of an hour. The local stack was stopped but its volume was kept, because the next gate reuses it. The challenge was deciding what to keep: the RDS ledger had no snapshot, so the evidence had to be complete before cleanup.

---

## **References**

### **Documentation**

- [**PostgreSQL explicit locking: row-level locks**](https://www.postgresql.org/docs/16/explicit-locking.html#LOCKING-ROWS)
- [**PostgreSQL write-ahead logging**](https://www.postgresql.org/docs/16/wal-intro.html): why a committed transaction survives a restart.
- [**Rebooting a DB instance in Amazon RDS**](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_RebootInstance.html)
- [**Amazon RDS event categories and messages**](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_Events.Messages.html)
- [**Amazon ECS services**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ecs_services.html)

### **GitHub repositories**

- [**BalericaAI/SEIR-Foundations `module3/seir_module3_lab03_gate03`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/seir_module3_lab03_gate03): course starter package.

---

## **Troubleshooting**

### **a. Programs that failed during the lab**

| **Symptom**                                                                      | Cause and fix                                                                                                                         |
| -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| **`/db/ready` 503 right after `up`, logs show `password authentication failed`** | The shared volume was created by Gate 01 with a different password. Reuse that password in `.env`, or delete the volume with approval |
| **Unit tests fail with `ModuleNotFoundError`**                                   | They ran under Windows Python. Use the Docker test command from runbook Step 2                                                        |
| **Outage script exits with `Did not observe HTTP 503`**                          | The database stopped and restarted too quickly to sample. Rerun it, or use the controlled observation step                            |
| **Never caught a 503 during the RDS reboot**                                     | Real downtime can be 10 to 15 seconds. Poll faster, or report the RDS events as the evidence                                          |
| **Deploy fails at `Database` with "Cannot find version"**                        | The pinned minor version was retired. Clean up the failed stack and ECR repository, update `EngineVersion`, and redeploy              |

### **b. Misconfiguration and version differences**

| **Symptom**                                          | Cause and fix                                                                                                       |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| **`AssertionError: Not clean seed state`**           | The two balances no longer total 150000. Another process changed the database, or it is not the seeded lab database |
| **`AssertionError: Insufficient synthetic balance`** | An account is below $25. Recreate the volume with approval                                                          |
| **Port 8080 already in use**                         | Another lab container is running. Find it with `docker ps`, then run `docker compose down` in that gate's folder    |
| **`/ready` 200 while the database is down**          | Expected. `/ready` checks COBOL only                                                                                |
| **Concurrent transfer returns 503**                  | Check RDS capacity, psycopg connection errors, and logs. Retry only with the same UUID                              |
| **Unbalanced ledger rows in any audit**              | Stop, preserve the evidence and logs, and investigate. Do not reset the database first                              |

### **c. Commands used to troubleshoot**

| **Purpose**                                      | Command                                                                                                                                                                       |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **RDS status during the reboot**                 | `aws rds describe-db-instances --db-instance-identifier "$CONFIRM_DB_IDENTIFIER" --region "$AWS_REGION" --query 'DBInstances[0].DBInstanceStatus' --output text`              |
| **Database identifier**                          | `aws cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$AWS_REGION" --query "Stacks[0].Outputs[?OutputKey=='DatabaseId'].OutputValue \| [0]" --output text` |
| **Local ledger audit**                           | `bash scripts/gate03_audit_local.sh`                                                                                                                                          |
| **Local database logs**                          | `docker compose logs --tail=80 db`                                                                                                                                            |
| **Restart the database after an aborted script** | `docker compose start db`                                                                                                                                                     |
| **Application 503s on AWS**                      | `aws logs tail <log-group> --since 30m --region "$AWS_REGION"`                                                                                                                |

---

## **Author and Contributors**

| **Role**           | **Name**                                                         |
| ------------------ | ---------------------------------------------------------------- |
| **Author**         | T.I.Q.S.                                                         |
| **Group Leader**   | John Sweeney                                                     |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack                         |
| **Cloud Platform** | Local Docker and AWS                                             |
| **Lab**            | Module 3 / Lab 03 / Gate 03                                      |
| **Project**        | Concurrent transactions, failure injection, and durable recovery |
| **Version**        | 1.0                                                              |
| **Last Updated**   | December 20, 2026                                                |

**Contributors:**

- **T.I.Q.S.:** local and AWS experiments, ledger audits, incident report, cleanup, redaction, and this record.
- **SEIR Foundations instructors:** lab design, starter package, and acceptance criteria.
