# **SEIR Module 3 Lab 03 — Gate 03 Incident Report**

**Student:** T.I.Q.S.   **Sandbox account (redacted):** [REDACTED_ACCOUNT_ID], `us-east-1`   **Date:** 2026-12-07 (05:13–05:35 UTC)

Two controlled interruptions were run against the synthetic ledger: a local PostgreSQL stop/start (Docker Compose) and a reboot of the Single-AZ RDS instance behind the Gate 02 ECS/ALB stack. Both caused short windows of HTTP 503 on database-backed endpoints only. No committed transfer was lost, no transfer was half-posted, and the total of all balances stayed 150000 cents throughout.

Evidence files are in this folder; screenshots are in [`../docs/images/`](../docs/images/).

---

## **Baseline**

|                  | Local (Compose)                       | AWS (Gate 02 stack)                                                                 |
| ---------------- | ------------------------------------- | ----------------------------------------------------------------------------------- |
| **Account 1001** | 99875 cents                           | 99875 cents                                                                         |
| **Account 1002** | 50125 cents                           | 50125 cents                                                                         |
| **Total**        | 150000 cents                          | 150000 cents                                                                        |
| **Service**      | `api` up, `db` healthy                | ECS desired 2 / running 2 / pending 0; 2 healthy ALB targets                        |
| **Database**     | PostgreSQL 16 container, named volume | RDS PostgreSQL 16.13, `available`, Single-AZ, `PubliclyAccessible=False`, encrypted |

Both baselines include one $1.25 `verify.sh` transfer posted before the experiments (1000.00 − 1.25 = 998.75). Preflight: 18 unit tests passed ([`A-preflight.txt`](A-preflight.txt)); AWS baseline from `verify_aws.sh` PASS ([`D2-aws-baseline.txt`](D2-aws-baseline.txt)).

---

## **Experiment 1 — Concurrent transactions**

`python3 scripts/gate03_stress.py --base http://127.0.0.1:8080 --workers 8 --ack-synthetic` ([`B-stress-and-audit.txt`](B-stress-and-audit.txt))

| **Check**                                                            | Result                                                                                         |
| -------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| **Workers**                                                          | 8 threads                                                                                      |
| **20 unique transfers, $1.00 each, alternating direction 1001⇄1002** | **20/20 HTTP 200 `POSTED`**, all `replayed:false`; balances returned exactly to baseline       |
| **12 simultaneous requests with one UUID ($1.25)**                   | **1 posted + 11 replays**; $1.25 moved exactly once                                            |
| **Same UUID, different amount ($2.50)**                              | **HTTP 409**, zero state change                                                                |
| **Insufficient funds ($999,999.99 from 1002)**                       | **HTTP 409**, zero state change                                                                |
| **Same rejected UUID re-sent with a valid $1.00**                    | **HTTP 200 `replayed:false`** — proves the rejected attempt left no transfer row behind        |
| **Balances before → after**                                          | 99875 / 50125 → **99850 / 50150** (net −$0.25 from 1001: +$1.25 out, $1.00 back); total 150000 |

Audit after the stress test: 23 transfers, 46 ledger entries, **0 unbalanced rows**, **0 transfers missing ledger entries**, total 150000 cents.

---

## **Experiment 2 — PostgreSQL interruption**

**2a. Local Compose `db` stop/start** — `ACK_LOCAL_OUTAGE=yes bash scripts/gate03_outage_local.sh` ([`C-local-outage.txt`](C-local-outage.txt))

|                                   |                                                                  |
| --------------------------------- | ---------------------------------------------------------------- |
| **Started at**                    | 05:13:51Z                                                        |
| **During outage**                 | `/health` **200**, `/ready` (COBOL) **200**, `/db/ready` **503** |
| **Restored at**                   | 05:14:00Z (about 9 s)                                            |
| **`/db/ready` after restoration** | **200**                                                          |
| **Balances**                      | 99850 / 50150 before and after — unchanged                       |

A second, controlled observation held the database down from 05:14:15Z to 05:14:28Z:

| **Request while DB down**                               | Result                                                                                   |
| ------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| **`GET /health`, `GET /ready`**                         | 200, 200                                                                                 |
| **`POST /v1/interest` (COBOL only)**                    | **200** — `interest 100.00`                                                              |
| **`GET /v1/accounts/1001`**                             | **503** `database unavailable`                                                           |
| **`POST /v1/transfers` ($1.00, new UUID `55ab02b2-…`)** | **503** `database unavailable`                                                           |
| **Same UUID retried after recovery**                    | **200 `replayed:false`** — the outage request committed nothing; posted exactly once now |

**2b. AWS RDS reboot** — see Experiment 3.

**Errors observed and logs captured:** API access logs show `GET /db/ready ... 503` locally (`docker compose logs api`, in `C-local-outage.txt`) and, on AWS, `GET /db/ready ... 503 Service Unavailable` at 05:23:53.592Z and `POST /v1/transfers ... 503 Service Unavailable` at 05:23:55.469Z in CloudWatch:

![CloudWatch log lines with 503 Service Unavailable during the RDS reboot](../docs/images/D3-cloudwatch-503-during-reboot.png)

**Note:** the Gate 02 ALB health check uses `/ready` (COBOL), **not** `/db/ready`. That is why targets stayed healthy in Experiment 3.

---

## **Experiment 3 — RDS reboot (sandbox only)**

`ACK_RDS_REBOOT=yes bash scripts/gate03_rds_reboot.sh`, polled every ~7 s ([`D3-rds-reboot.txt`](D3-rds-reboot.txt))

|                                            |                                                                                                                                                                               |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Reboot requested?**                      | **Yes**, 05:23:30Z, student sandbox, stack redeployed from this folder for the exercise                                                                                       |
| **Database identifier**                    | `seir-m3-lab03-gate02-database-jg5hnyvp2uix`                                                                                                                                  |
| **RDS status transition**                  | `available` → `rebooting` (t+4 s … t+53 s) → `available` (t+60 s)                                                                                                             |
| **RDS events**                             | `DB instance shutdown` 05:23:47Z → `DB instance restarted` 05:24:00Z                                                                                                          |
| **`/db/ready` through the ALB**            | 200 → **503 at t+18 s** (05:23:53Z) → 200 from t+25 s on                                                                                                                      |
| **`/health`, `/ready` through the ALB**    | **200 every poll**                                                                                                                                                            |
| **Healthy ALB targets**                    | **2 every poll** — no target was marked unhealthy                                                                                                                             |
| **ECS tasks**                              | 2 running throughout; no task stopped, replaced or redeployed                                                                                                                 |
| **Write during the outage**                | `POST /v1/transfers` $1.00, UUID `34acf0fc-…` → **503** `database unavailable`                                                                                                |
| **Same UUID after recovery**               | **200 `replayed:false`**, then **200 `replayed:true`** on the next replay                                                                                                     |
| **Recovery time observed**                 | database unreachable roughly 13 s (shutdown→restarted); RDS reported `rebooting` ~56–60 s; fully recovered (RDS `available` + `/db/ready` 200 three polls in a row) at t+74 s |
| **Balances**                               | 99875 / 50125 before → 99775 / 50225 after the retried $1.00 posted once; total 150000                                                                                        |
| **No forced failover; Single-AZ instance** | **Confirmed** — `MultiAZ False`; plain `reboot-db-instance`, no `--force-failover`                                                                                            |

![RDS Recent events: DB instance shutdown then restarted](../docs/images/D1-rds-events-shutdown-restarted.png)

![Target group: 2 healthy, 0 unhealthy after the reboot](../docs/images/D2-target-group-healthy-through-reboot.png)

![ECS service events: steady state at 21:20, no task replacement during the 21:23 reboot](../docs/images/D4-ecs-service-no-task-replacement.png)

---

## **Integrity evidence**

|                                                                                 | Local (final, [`E-final-audit-and-local-cleanup.txt`](E-final-audit-and-local-cleanup.txt)) | AWS (final)                                                           |
| ------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| **Sum of balances**                                                             | **150000 cents** (99750 + 50250)                                                            | **150000 cents** (99775 + 50225)                                      |
| **Ledger entries per transfer**                                                 | **2 for all 24 transfers** (48 entries)                                                     | not queried directly (RDS is private); API conservation checks passed |
| **Unbalanced transfer query (`HAVING SUM(delta_cents) <> 0 OR COUNT(*) <> 2`)** | **0 rows**                                                                                  | —                                                                     |
| **Missing ledger query**                                                        | **0**                                                                                       | —                                                                     |

---

## **Root cause and analysis**

**What failed:** only the database tier, and only on purpose — the PostgreSQL container was stopped, and the RDS instance was rebooted. Nothing in the application, COBOL binary, ECS service, ALB or network failed.

**What stayed healthy:** the FastAPI processes (`/health` 200 throughout), the COBOL backend (`/ready` 200 and `/v1/interest` 200 while the DB was down), both ECS tasks, and both ALB targets. Only endpoints that read or write the ledger returned 503, and they fail closed: `database unavailable`, never a partial result.

**Why no committed transaction disappeared:** every transfer is one PostgreSQL transaction that inserts the `transfers` row, locks both accounts (`FOR NO KEY UPDATE`, ascending ID), updates both balances and inserts two offsetting `ledger_entries` — then commits. PostgreSQL writes the commit to its write-ahead log on durable storage before acknowledging it, and that storage (the named Compose volume / the RDS EBS volume) is not touched by a container stop or an instance reboot. A request that was not yet committed when the database went away is rolled back in full; the client got 503 and, because the `transfer_id` is the idempotency key, could retry safely — the retries above posted exactly once (`replayed:false`) and further retries replayed (`replayed:true`). The application containers hold no ledger state, so restarting or replacing them cannot lose data either.

**The four signals are different things:**

| **Signal**                            | Question it answers                                           | Behaviour in these incidents                |
| ------------------------------------- | ------------------------------------------------------------- | ------------------------------------------- |
| **`/health` — HTTP process liveness** | Is the FastAPI process up?                                    | 200 throughout                              |
| **`/ready` — COBOL readiness**        | Can the API run the COBOL calculations? (what the ALB checks) | 200 throughout                              |
| **`/db/ready` — database readiness**  | Can the API reach PostgreSQL right now?                       | 503 during each outage, 200 after           |
| **Transaction integrity**             | Is every committed transfer complete and balanced?            | Held: 0 unbalanced, 0 missing, total 150000 |

Liveness and readiness are point-in-time availability signals; integrity is a property of committed data and is verified by the audit, not by any health endpoint.

---

## **Corrective actions**

1. **Readiness model:** route traffic with database awareness, but deliberately. Either add `/db/ready` to a combined readiness endpoint, or keep the ALB on `/ready` and alarm on `/db/ready` failures and 5xx rates. A DB-gated ALB check would pull **every** target during a DB blip (all tasks share one DB), turning a 13-second degraded window into a full outage, so the combined check needs a longer unhealthy threshold than the expected reboot/failover time, plus client retries with the same `transfer_id`.
2. **Deployment hardening:** run RDS **Multi-AZ** with automated backups and point-in-time recovery, and enable deletion protection and a final snapshot (this lab uses Single-AZ, 0-day backups and no snapshot only because the data is synthetic). Multi-AZ turns a reboot into a failover of typically 60–120 s with no data loss; backups protect against operator error such as an accidental stack deletion.

---

## **Cleanup / retention decision**

|                                                                                    |                                                                                                                                                                                                                                                                              |
| ---------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Local Compose stopped (volumes retained unless instructor authorizes deletion)** | **Stopped** with `docker compose down` at 05:27Z. Volume `seir-m3-lab03_pgdata` **retained** (final state 99750 / 50250, 24 transfers). Delete with `docker compose down -v` only after instructor approval.                                                                 |
| **AWS stack retained/cleaned up by instructor**                                    | **Cleaned up** by the student after the reboot evidence was captured: `cleanup_aws.sh` deleted the stack (RDS, NAT, ALB, ECS, VPC, secret) and the ECR repository — see [`D5-aws-cleanup.txt`](D5-aws-cleanup.txt). The RDS ledger was synthetic and is permanently deleted. |

![CloudFormation deleted stacks: seir-m3-lab03-gate02 DELETE_COMPLETE (this gate's run, created 21:13, and the earlier Gate 02 run)](../docs/images/D5-cleanup-stack-delete-complete.png)
