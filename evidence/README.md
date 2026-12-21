# **Lab 02 submission evidence**

Evidence for SEIR Foundations Module 3 Lab 02, *COBOL as an always-on financial service on Amazon ECS Fargate*. All text evidence here comes from one complete run on **2026-11-28 (UTC)**:

1. Local tests.
2. Deploy.
3. Verify.
4. Failure exercise.
5. Cleanup.

The commands that produced each file are in [**docs/RUNBOOK.md**](../docs/RUNBOOK.md). The evidence is split across three places:

- **`evidence/`** (this folder): local tests, deployment, verification and cleanup.
- [**`failure/evidence/`**](../failure/evidence/): the failure exercise and the incident report.
- [**`docs/images/`**](../docs/images/README.md): 15 console screenshots. These were captured during the earlier complete run on 2026-11-15, which used the same template and steps, so their task IDs, IPs and resource names differ from the text evidence below.

---

## **Run summary**

| **Field**            | Value                                                                               |
| -------------------- | ----------------------------------------------------------------------------------- |
| **Date (UTC)**       | 2026-11-28                                                                          |
| **Region**           | `us-east-1`                                                                         |
| **Stack**            | `seir-lab02-cobol`, created 01:29:27 UTC, deleted 03:27:48 UTC                      |
| **Image**            | `seir-lab02-cobol:20261128012832`, pushed to ECR at 01:29:24 UTC                    |
| **ECS cluster**      | `seir-lab02-cobol-Cluster-Rfkcu11wzmDL`                                             |
| **ECS service**      | `seir-lab02-cobol-Service-4mesqKK7kTQR` (desired 2, Fargate)                        |
| **Log group**        | `seir-lab02-cobol-Logs-xyUf9zZj3m8Q`                                                |
| **Endpoint**         | `http://seir-lab-ALB-dFRwMrdQxZaB-1309749798.us-east-1.elb.amazonaws.com`           |
| **Failure exercise** | One task stopped at 01:47:51 UTC; back to desired 2 / 2 healthy in 56s              |
| **Cleanup**          | Stack `DELETE_COMPLETE`, ECR repository deleted, nothing billable left              |
| **Incident report**  | [**`failure/evidence/incident_report.md`**](../failure/evidence/incident_report.md) |

---

## **Submission checklist**

| **#** | README checklist item                            | Evidence                                                                             | Status |
| ----- | ------------------------------------------------ | ------------------------------------------------------------------------------------ | ------ |
| **1** | Local Docker and GnuCOBOL app responds           | `01_unit_tests.txt`, `01_local_endpoints.txt`                                        | Done   |
| **2** | Image present in Amazon ECR                      | `04_ecr.txt`, screenshot 05                                                          | Done   |
| **3** | ECS desired and running count show 2             | `04_verify.txt`, screenshot 01                                                       | Done   |
| **4** | Two healthy target-group IPs across AZs          | `04_verify.txt`, `04_tasks.txt`, screenshots 02-03                                   | Done   |
| **5** | Interest, loan and transfer responses documented | `01_local_endpoints.txt`, `04_verify.txt`                                            | Done   |
| **6** | Screenshots of one stopped task and replacement  | Screenshots 06-11 (with 07, 08 and 11 part 2), `failure/evidence/step3_*`, `step4_*` | Done   |
| **7** | CloudWatch log evidence and incident report      | `04_logs.txt`, screenshot 04, `failure/evidence/incident_report.md`                  | Done   |
| **8** | Cleanup confirmation                             | `07_cleanup.txt`, `07_cleanup_verified.txt`, screenshot 12                           | Done   |

---

## **Key results**

| **Check**                                    | Expected                        | Result                                                       | Evidence                                       |
| -------------------------------------------- | ------------------------------- | ------------------------------------------------------------ | ---------------------------------------------- |
| **Unit tests**                               | All pass                        | 2 tests, `OK`                                                | `01_unit_tests.txt`                            |
| **Local `/health` and `/ready`**             | `alive`, `ready`                | `{"status": "alive"}`, `{"status": "ready"}`                 | `01_local_endpoints.txt`                       |
| **Service counts**                           | desired 2, running 2, pending 0 | 2 / 2 / 0                                                    | `04_verify.txt`, screenshot 01                 |
| **Target health**                            | 2 healthy targets in 2 AZs      | 10.72.11.148 (us-east-1a), 10.72.12.201 (us-east-1b)         | `04_verify.txt`, `04_tasks.txt`, screenshot 02 |
| **`GET /ready` through the ALB**             | `{"status": "ready"}`           | `{"status": "ready"}`                                        | `04_verify.txt`                                |
| **`POST /v1/interest` 1000.00, 5.00%, 2y**   | interest 100.00, total 1100.00  | interest 100.00, total 1100.00                               | `01_local_endpoints.txt`, `04_verify.txt`      |
| **`POST /v1/loan-payment` 1200.00, 0%, 12m** | monthly payment 100.00          | monthly payment 100.00                                       | `01_local_endpoints.txt`, `04_verify.txt`      |
| **`POST /v1/transfer/validate` 250 / 500**   | `APPROVED`, `posted: false`     | `APPROVED`, `posted: false`                                  | `01_local_endpoints.txt`, `04_verify.txt`      |
| **`GET /v1/info` x12**                       | Both tasks answer               | 6 calls each to `ip-10-72-11-148` and `ip-10-72-12-201`      | `04_verify.txt`                                |
| **CloudWatch request logs**                  | One line per request            | 15 request lines: 8 from `7383597e...`, 7 from `5aaa2fcb...` | `04_logs.txt`, screenshot 04                   |
| **ECR image**                                | Timestamp-tagged image          | `20261128012832`                                             | `04_ecr.txt`, screenshot 05                    |
| **Cleanup**                                  | Nothing billable left           | Stack and repository gone; no NAT, EIP, ALB or cluster       | `07_cleanup_verified.txt`, screenshot 12       |

---

## **Failure exercise results**

All scripted steps passed (`python failure/tests/run_failure_exercise.py`). Times are measured from the `stop-task` request at 01:47:51 UTC.

| **Since stop** | Event                                                                                 | Evidence             |
| -------------- | ------------------------------------------------------------------------------------- | -------------------- |
| **-28s**       | Healthy baseline: 2 running tasks, 2 healthy targets                                  | `step1_*`            |
| **0s**         | `5aaa2fcb...` (us-east-1b, 10.72.12.201) stopped, stop code `UserInitiated`           | `step2_*`, `step3_*` |
| **3s**         | ECS started replacement task `848bdf72...`                                            | `step4_*.json`       |
| **12s**        | ECS deregistered the old target; it starts `draining`                                 | `step4_*.json`       |
| **41s**        | Replacement target registered (10.72.12.164, us-east-1b)                              | `step4_*.json`       |
| **45s**        | Replacement task `RUNNING`                                                            | `step4_*.json`       |
| **50s**        | ECS event: service has reached a steady state                                         | `step4_*.json`       |
| **56s**        | Replacement target `healthy`: desired 2 / running 2 / 2 healthy                       | `step5_*`            |
| **1m 14s**     | `/ready` and `/v1/interest` correct; `/v1/info` 6 / 6 across survivor and replacement | `step6_*.json`       |
| **6m 38s**     | Old task `STOPPED` after draining, container exit code 137                            | `step3_stopped_*`    |

The surviving task `7383597e...` (us-east-1a, 10.72.11.148) stayed healthy throughout, so the service ran at half capacity rather than going down. The replacement was first seen `healthy` at 56s, 15 seconds after ECS registered it. Almost all of the recovery time was ECS and Fargate starting the replacement task.

---

## **Files in `evidence/`**

| **File**                      | Runbook section | Contents                                                                   |
| ----------------------------- | --------------- | -------------------------------------------------------------------------- |
| **`01_unit_tests.txt`**       | 1.1             | Adapter validation unit tests                                              |
| **`01_local_endpoints.txt`**  | 1.3             | Local container: `/health`, `/ready`, interest, loan and transfer          |
| **`03_deploy.txt`**           | 3.1             | Full `deploy.sh` output: build, ECR push, CloudFormation and stack outputs |
| **`04_verify.txt`**           | 4.1             | `verify.sh`: service counts, target health, endpoint calls, `/v1/info` x12 |
| **`04_tasks.txt`**            | 4.3             | Both tasks with status, AZ and private IP                                  |
| **`04_logs.txt`**             | 4.4             | CloudWatch adapter request records                                         |
| **`04_ecr.txt`**              | 4.5             | Images in the ECR repository                                               |
| **`07_cleanup.txt`**          | 7               | Output of a second `cleanup.sh` run, after the stack was already deleted   |
| **`07_cleanup_verified.txt`** | 7               | Stack create/delete times and checks that no lab resources remain          |

---

## **Files in `failure/evidence/`**

| **File**                                      | Failure step | Contents                                                 |
| --------------------------------------------- | ------------ | -------------------------------------------------------- |
| **`incident_report.md`**                      | 7            | Incident report: summary, timeline, events, stopped task |
| **`step1_healthy_targets.txt/.json`**         | 1            | Healthy baseline before the stop                         |
| **`step2_stop_task.json`**                    | 2            | `stop-task` request, stopped task and survivor           |
| **`step3_stop_reason_and_events.json`**       | 3            | Stop code, stopped reason, first service events          |
| **`step3_stopped_task_final.json`**           | 3b           | Stopped task final status and exit code 137              |
| **`step4_replacement_and_registration.json`** | 4            | Replacement task and target timeline, full event text    |
| **`step5_steady_state.txt/.json`**            | 5            | Recovered snapshot and recovery time                     |
| **`step6_ready_and_interest.json`**           | 6            | Post-recovery `/ready`, `/v1/interest` and `/v1/info`    |
| **`state.json`**                              | 1-6          | Values passed between the scripts (internal)             |

---

## **Notes**

- **Incident report.** `failure/evidence/incident_report.md` covers this run only and includes the 9-sentence summary. To rebuild it, run `python failure/tests/step7_write_incident_report.py --summary-file <summary file>`; running step 7 without that option replaces the summary with the generated draft.
- **Cleanup evidence.** The stack was deleted at 03:27:48 UTC. `07_cleanup.txt` was saved by a later `cleanup.sh` run: deleting a stack that no longer exists succeeds silently, and the script then stopped at the ECR `RepositoryNotFoundException` because the repository was already gone, so its confirmation checks never ran. `07_cleanup_verified.txt` records those checks: no stack, ECR repository, NAT gateway, Elastic IP, load balancer or ECS cluster remains.
- **Screenshots vs text evidence.** The screenshots in `docs/images/` are from the 2026-11-15 run. They show the same console views and results, but with that run's task IDs, IPs and resource names.
- **`03_deploy.txt`** contains a few terminal colour codes, such as `[33m`, from Docker's warning output. They're harmless.
- **Untagged ECR rows.** `04_ecr.txt` shows two untagged entries next to the tag. That's normal for Docker Desktop: the tag points to an image index, which is pushed together with the image and a small build attestation.
- **Redacted for sharing.** The AWS account ID is replaced with `XXXXXXXXXXXX` in every evidence file (same length, so ARNs and CLI tables keep their shape) and blurred in the screenshots. The public IP used for `ALLOWED_CIDR` is replaced with the documentation address `203.0.113.10` in the runbook. Old archives and zips that still hold unredacted data are excluded by `.gitignore`.
