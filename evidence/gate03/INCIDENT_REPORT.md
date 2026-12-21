# **Gate 03 Incident Report — ECS desired-state recovery exercise**

> Completed from `INCIDENT_REPORT_TEMPLATE.md`. Every value below comes from a file in
> `evidence/gate03/`. Times are UTC exactly as they appear in the evidence. The account ID,
> IAM user and public IP are redacted.

---

## **1. Identification**

| **Field**                      | Value                                                                             |
| ------------------------------ | --------------------------------------------------------------------------------- |
| **Student name**               | T.I.Q.S.                                                                          |
| **Date of exercise (UTC)**     | 2026-12-07                                                                        |
| **AWS region**                 | us-east-1                                                                         |
| **CloudFormation stack name**  | `seir-lab02-cobol` (Gate 02 stack, redeployed 01:15–01:24Z for this exercise)     |
| **ECS cluster / service**      | `seir-lab02-cobol-Cluster-lh4PlEqy7sZY` / `seir-lab02-cobol-Service-NJp60Ok1POLY` |
| **Instructor-approved window** | yes — the student approved running the exercise in their own sandbox account      |

---

## **2. Baseline (before the controlled stop)**

| **Field**                              | Value                                       |
| -------------------------------------- | ------------------------------------------- |
| **Baseline evidence directory**        | `evidence/gate03/baseline-20261207T012442Z` |
| **Baseline result**                    | **PASS** (`02-baseline-output.txt`)         |
| **Desired / running / pending counts** | 2 / 2 / 0                                   |
| **ALB targets (total / healthy)**      | 2 / 2                                       |
| **Task A ID suffix (last 12 chars)**   | `9f8218e9a7cd` — us-east-1b, 10.72.11.185   |
| **Task B ID suffix (last 12 chars)**   | `a21df12f2f07` — us-east-1a, 10.72.10.250   |

Screenshots: [`docs/images/01-baseline-ecs-2-running.jpg`](../../docs/images/01-baseline-ecs-2-running.jpg) (2 running, 0 pending) and [`docs/images/02-baseline-target-group-2-healthy.jpg`](../../docs/images/02-baseline-target-group-2-healthy.jpg) (2 healthy, one per AZ).

---

## **3. Controlled failure injection**

| **Field**                              | Value                                                                                                                     |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| **Full ARN of the task you stopped**   | `arn:aws:ecs:us-east-1:[REDACTED_ACCOUNT_ID]:task/seir-lab02-cobol-Cluster-lh4PlEqy7sZY/7830bf56b75447fdbf8e9f8218e9a7cd` |
| **UTC time `stop-task` was issued**    | 2026-12-07T01:26:02Z (`stoppingAt` 01:26:02.605Z)                                                                         |
| **Stop reason recorded by the script** | `SEIR Gate03 controlled desired-state recovery exercise` (`stopCode: UserInitiated`)                                      |
| **Stop evidence file**                 | `evidence/gate03/stop-20261207T012559Z.json`                                                                              |

`stop-task` was issued **once**, against one task, after the script re-checked live 2/2 health and confirmed the ARN was a RUNNING member of this service (`03-stop-output.txt`).

---

## **4. Observed recovery timeline**

| **Field**                                                     | Value                                                                              |
| ------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| **Observe evidence directory**                                | `evidence/gate03/observe-20261207T012612Z`                                         |
| **UTC time counts first dropped below 2 running / 2 healthy** | 01:26:16Z running=1 (ALB still 2 healthy); 01:26:31Z healthy=1                     |
| **UTC time running returned to 2**                            | 01:27:30Z                                                                          |
| **UTC time ALB reported two healthy targets again**           | 01:27:16Z                                                                          |
| **Total polls / poll interval used**                          | 6 polls / 10 s configured (about 15 s actual, including API time)                  |
| **Any `initial` / `draining` target states seen?**            | `draining` yes (old target, from 01:26:31Z on); `initial` not caught between polls |

`timeline.csv`:

```text
utc_timestamp,desired,running,pending,targets_total,targets_healthy,target_states
2026-12-07T01:26:16Z,2,1,0,2,2,healthy+healthy
2026-12-07T01:26:31Z,2,1,1,2,1,draining+healthy
2026-12-07T01:26:46Z,2,1,1,2,1,draining+healthy
2026-12-07T01:27:01Z,2,1,1,2,1,draining+healthy
2026-12-07T01:27:16Z,2,1,1,3,2,draining+healthy+healthy
2026-12-07T01:27:30Z,2,2,0,3,2,draining+healthy+healthy
```

ECS service events (UTC, from `collect-20261207T012751Z/service-events.json`; see also [`docs/images/05-ecs-service-events-replacement.jpg`](../../docs/images/05-ecs-service-events-replacement.jpg)):

```text
01:26:25.940Z  deregistered 1 targets in target-group seir-l-Targe-GVAVSWGHY3PC
01:26:25.950Z  task set ecs-svc/4014908351828771430 has begun draining connections on 1 tasks.
01:26:26.805Z  has started 1 tasks: (task e3cc2b2eb8a7401c8afc8e434453b9a3).   <- replacement
01:27:03.822Z  registered 1 targets in target-group seir-l-Targe-GVAVSWGHY3PC
01:27:22.556Z  has reached a steady state.
```

From the stop to the replacement launching took **about 24 s**. From the stop to 2 running, 0 pending and 2 healthy targets took **about 88 s**.

---

## **5. Replacement proof**

| **Field**                            | Value                                                                               |
| ------------------------------------ | ----------------------------------------------------------------------------------- |
| **Retained task ID suffix**          | `a21df12f2f07` (us-east-1a)                                                         |
| **Stopped task ID suffix**           | `9f8218e9a7cd` (us-east-1b)                                                         |
| **New (replacement) task ID suffix** | `8e434453b9a3` (us-east-1b, 10.72.11.128)                                           |
| **`gate03_compare.sh` result**       | **PASS** — exactly one task was replaced and one survived (`05-compare-output.txt`) |

ECS launched the replacement in the **same AZ** as the stopped task, so the service stayed spread across both AZs.

---

## **6. Post-recovery verification**

Through the ALB after the service was stable (`08-post-recovery-endpoints.txt`):

- `GET /health`: `{"status":"healthy"}` — HTTP 200
- `GET /ready`: `{"status":"ready"}` — HTTP 200
- `GET /v1/info`: `{"hostname":"ip-10-72-10-250.ec2.internal","version":"gate02"}` — HTTP 200
- `POST /v1/interest` (1000.00 @ 5.00% × 2 years): `{"interest":"100.00","total":"1100.00","currency":"USD","method":"simple"}` — HTTP 200
- `POST /v1/loan-payment` (1200.00 @ 0.00% × 12 months): `{"monthly_payment":"100.00","currency":"USD"}` — HTTP 200
- `POST /v1/transfer/validate` (250.00 against 500.00): `{"decision":"APPROVED","posted":false}` — HTTP 200

Six repeated `/v1/info` calls alternated between `ip-10-72-10-250` (retained) and `ip-10-72-11-128` (replacement), so the ALB is routing to the new task.

---

## **7. Local readiness-contract demonstration (Step 5)**

| **Field**                                       | Value   |
| ----------------------------------------------- | ------- |
| **`/health` HTTP code with broken `COBOL_BIN`** | **200** |
| **`/ready` HTTP code with broken `COBOL_BIN`**  | **503** |

Source: `local-readiness.txt`. The container ran locally on port 8099 with `COBOL_BIN=/not/a/real/finance`, and nothing in ECS was changed.

A target group whose health check is `/ready` would get 503 from this container. After 2 failed checks (20 s apart) it would mark the target **unhealthy** and stop sending it traffic. If the health check were `/health`, the same container would stay **healthy** and keep receiving requests, and every `/v1/*` calculation would fail. `/health` only proves the web process is alive; `/ready` proves the COBOL dependency the service exists to provide actually works.

---

## **8. Engineering explanation**

At 01:26:02Z I issued `stop-task` against one of the two service tasks. ECS recorded it as `UserInitiated` with my reason string and moved it to `DEACTIVATING`/`STOPPED`. Within a second, the service deregistered that task's target from the ALB and started draining its connections. Because the service's desired count is still 2 and only one task was running, ECS acted as a desired-state controller and launched a replacement 24 s after the stop. No human scaled anything. The ECS view and the ALB view disagreed during recovery, in both directions. At 01:26:16Z ECS already reported `running=1`, while the ALB still showed 2 healthy targets because deregistration hadn't propagated yet. At 01:27:16Z the ALB showed the new target healthy while ECS still reported `running=1, pending=1`. The old target then stayed in `draining` for the ALB's deregistration delay (up to 300 s), well after ECS had replaced it. The service events explained *why* each change happened: deregister, drain, "started 1 tasks", register, steady state. The stopped task's `stoppedReason` proved the outage was my controlled stop and not a crash. CloudWatch showed the replacement start (`Application startup complete` at 01:26:53Z), followed by ALB `/ready` health checks returning 200. So a recovery claim needs all three signals together — ECS counts, ALB target health, and real API responses — not just `runningCount=2`. Because the ALB only routes to targets that pass `/ready`, using the endpoint that exercises the COBOL dependency is what keeps a broken-but-alive task from serving traffic.

---

## **9. Cleanup**

| **Field**                                                                      | Value                                                                                                                                                                                                                   |
| ------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Cleanup performed (UTC time)**                                               | 2026-12-07T01:30:12Z → 01:39:59Z, exit 0                                                                                                                                                                                |
| **`ACK_DELETE=yes bash scripts/cleanup.sh` output attached**                   | yes — `10-cleanup.txt`                                                                                                                                                                                                  |
| **Console check: no stack / ALB / NAT / EIP / ECS service / ECR repo remains** | yes — CLI check after cleanup: stack `does not exist`, ECR `RepositoryNotFoundException`, and no cluster, lab VPC, NAT gateway, Elastic IP, load balancer or log group. Console screenshots 08–13 (below) show the same |
| **If the environment was intentionally kept: instructor approval reference**   | n/a — environment deleted                                                                                                                                                                                               |

Console screenshots after cleanup (us-east-1, redacted):

| **Screenshot**                                                                                           | Shows                                                                                                                 |
| -------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| **[`08-cleanup-cloudformation-no-stack.jpg`](../../docs/images/08-cleanup-cloudformation-no-stack.jpg)** | CloudFormation: no active stack matching `seir-lab02`                                                                 |
| **[`09-cleanup-ecs-no-clusters.jpg`](../../docs/images/09-cleanup-ecs-no-clusters.jpg)**                 | ECS: Clusters (0)                                                                                                     |
| **[`10-cleanup-no-nat-gateways.jpg`](../../docs/images/10-cleanup-no-nat-gateways.jpg)**                 | VPC: No NAT gateways found                                                                                            |
| **[`11-cleanup-no-elastic-ips.jpg`](../../docs/images/11-cleanup-no-elastic-ips.jpg)**                   | EC2: No Elastic IP addresses found in this Region                                                                     |
| **[`12-cleanup-no-load-balancers.jpg`](../../docs/images/12-cleanup-no-load-balancers.jpg)**             | EC2: no load balancers                                                                                                |
| **[`13-cleanup-ecr-no-lab-repo.jpg`](../../docs/images/13-cleanup-ecr-no-lab-repo.jpg)**                 | ECR: filter `seir-lab02` returns no matches. The one other repo in the account predates this lab and isn't part of it |

---

## **Evidence index**

| **File / folder**                                          | Contents                                                                                                            |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| **`00-gate02-redeploy.log`, `00-gate02-verify.txt`**       | Gate 02 prerequisite: redeploy and `PASS: desired=2, running=2, 2 healthy IP targets`                               |
| **`01-sts-identity.txt`**                                  | Account check (Step 0)                                                                                              |
| **`02-baseline-output.txt`, `baseline-20261207T012442Z/`** | Step 1 baseline, PASS                                                                                               |
| **`03-stop-output.txt`, `stop-20261207T012559Z.json`**     | Step 2 controlled stop                                                                                              |
| **`04-observe-output.txt`, `observe-20261207T012612Z/`**   | Step 3 timeline, smoke tests, RECOVERY CONFIRMED                                                                    |
| **`05-compare-output.txt`**                                | Step 3 replacement proof, PASS                                                                                      |
| **`06-collect-output.txt`, `collect-20261207T012751Z/`**   | Step 4 diagnostics (service, targets, running and stopped tasks, events, log streams)                               |
| **`07-recovery-details.txt`**                              | Stopped reason, AZ placement before and after, service events, target health                                        |
| **`08-post-recovery-endpoints.txt`**                       | Six endpoints with HTTP codes and load balancing                                                                    |
| **`09-cloudwatch-app-logs.txt`**                           | `aws logs tail` of the application logs (30 min)                                                                    |
| **`local-readiness.txt`**                                  | Step 5 local `/health=200`, `/ready=503`                                                                            |
| **`10-cleanup.txt`**                                       | Step 7 cleanup and post-cleanup verification                                                                        |
| **[`docs/images/01`–`07`](../../docs/images/)**            | Screenshots (redacted): baseline, during the stop, after recovery, service events, target draining, CloudWatch logs |
| **[`docs/images/08`–`13`](../../docs/images/)**            | Cleanup screenshots (redacted): no stack, cluster, NAT gateway, Elastic IP, load balancer or lab ECR repo           |
