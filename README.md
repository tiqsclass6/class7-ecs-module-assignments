# **SEIR Foundations — Module 3 / Lab 02 / Gate 03: ECS Desired-State Recovery and Incident Response**

> Stop one of the two Gate 02 Fargate tasks on purpose, watch ECS replace it, and prove the recovery with task identity, target health, and working API calls instead of assuming it.

**![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Lab%2002%20Gate%2003-1F6FEB?style=for-the-badge)**
**![AWS ECS Fargate](https://img.shields.io/badge/AWS-ECS%20Fargate-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![CloudFormation](https://img.shields.io/badge/IaC-CloudFormation-FF4F8B?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![Recovery](https://img.shields.io/badge/recovery-88%20s%20to%20steady%20state-2EA043?style=for-the-badge)**
**![Incident report](https://img.shields.io/badge/incident%20report-completed-5B4B8A?style=for-the-badge)**
**![Teardown](https://img.shields.io/badge/teardown-verified-2EA043?style=for-the-badge)**

---

## **Lab Overview**

**What the lab does.** The Gate 02 stack runs an ALB behind a public IPv4 `/32` allowlist, with two private Fargate tasks that run FastAPI and GnuCOBOL, CloudWatch logs, and NAT egress. ECS keeps `DesiredCount: 2`, and the ALB checks `/ready` so the COBOL dependency is exercised. Gate 03 stops exactly one task and records how the service heals itself.

**What it builds on.** [Gate 01](../seir_lab02_gate01/README.md) built and proved the image locally. [Gate 02](../seir_lab02_gate02/README.md) deployed it. This folder keeps the Gate 02 application and CloudFormation template and adds the controlled-failure scripts and the incident report template. Gate 03 does not add RDS, authentication, AI agents, or real banking transactions.

**Why it matters.** An ECS service is a desired-state controller: stopping a task should make ECS replace it. But the service `runningCount`, the target group's `healthy` status, and FastAPI `/health` are different observations. A service can report running tasks while the load balancer reports unhealthy targets, so recovery has to be proven.

**Learning outcomes.**

1. Establish a clean baseline: desired 2, running 2, two healthy targets.
2. Stop exactly one running service task and observe the replacement.
3. Separate ECS service events, stopped reasons, target group health, CloudWatch logs, and application readiness.
4. Show locally that a broken COBOL backend leaves `/health` at 200 while `/ready` returns 503.
5. Write an evidence-backed incident report and clean up the billable infrastructure.

**Course source.** [**SEIR-Foundations `module3/lesson2_cobol/gate03`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/lesson2_cobol/gate03). Jira reference M3-1. This lab is not synced to Jira.

**Status.** Complete on 2026-12-07 (UTC) in the student sandbox. The Gate 02 stack was redeployed from 01:15 to 01:24 UTC for this exercise. The stopped task was replaced in the same AZ, and the service was back to 2 running and 2 healthy targets about 88 seconds after the stop. Every submission item is recorded in the [incident report](evidence/gate03/INCIDENT_REPORT.md).

---

## **Requirements**

| **Tool**             | Used for                                                                             |
| -------------------- | ------------------------------------------------------------------------------------ |
| **Gate 02 stack**    | A running `seir-lab02-cobol` stack at desired 2, running 2, with two healthy targets |
| **AWS CLI v2**       | Baseline, controlled stop, observation, diagnostics, and cleanup                     |
| **AWS Console**      | Screenshots of the ECS service, target group, service events, logs, and cleanup      |
| **CloudFormation**   | Redeploying and deleting the Gate 02 stack                                           |
| **Docker Desktop**   | Local broken-backend readiness demonstration in Step 5                               |
| **Python 3**         | Helper scripts                                                                       |
| **Git and Git Bash** | Every command in this gate                                                           |
| **curl**             | Endpoint checks through the ALB                                                      |

IAM permissions needed: read CloudFormation outputs, ECS services, tasks, and events, ELB target health, and CloudWatch logs, plus `ecs:StopTask` for the controlled stop. Use an instructor-approved window, because the stop briefly reduces capacity. No Terraform is used.

---

## **Project Structure**

```text
seir_lab02_gate03/
├── docs/
│   ├── RUNBOOK.md                   Start-to-finish checklist with expected output
│   └── images/                      Redacted console screenshots 01-13
├── evidence/
│   └── gate03/
│       ├── 00-gate02-redeploy.log ... 10-cleanup.txt
│       ├── baseline-20261207T012442Z/   Baseline JSON
│       ├── observe-20261207T012612Z/    Recovery timeline CSV and smoke tests
│       ├── collect-20261207T012751Z/    Service, target, task, event, and log metadata
│       ├── stop-20261207T012559Z.json   The one controlled stop
│       ├── local-readiness.txt          Local /health=200, /ready=503
│       └── INCIDENT_REPORT.md           Completed incident report
├── scripts/
│   ├── gate03_baseline.sh           Read-only baseline; must PASS before any stop
│   ├── gate03_stop_one.sh           Stops exactly one validated task
│   ├── gate03_observe.sh            Polls counts and targets until recovery
│   ├── gate03_compare.sh            Proves exactly one task was replaced
│   ├── gate03_collect.sh            Diagnostics collection
│   ├── gate03_local_readiness.sh    Local broken-COBOL container
│   ├── cleanup.sh                   Deletes the stack and the dedicated ECR repository
│   └── smoke.sh                     Six-endpoint smoke test
├── GATE03_INSTRUCTOR.md             Grading rubric, guardrails, and teaching checkpoints
├── INCIDENT_REPORT_TEMPLATE.md      Blank incident report
└── README.md                        This file
```

---

## **Steps Used to Complete This Lab**

The full checklist with every expected output is in [`docs/RUNBOOK.md`](docs/RUNBOOK.md). Times below are from the 2026-12-07 run.

1. **Identify the sandbox.** Confirm the account and region before doing anything disruptive. The Gate 02 stack had been cleaned up, so it was redeployed first and verified at `PASS: desired=2, running=2, 2 healthy IP targets`.

   ```bash
   export AWS_REGION=us-east-1
   export STACK_NAME=seir-lab02-cobol
   aws sts get-caller-identity
   ```

2. **Capture the baseline (read-only).** The baseline must pass before any task is touched. Result: PASS, 2/2/0, two healthy targets, one task in each AZ.

   ```bash
   bash scripts/gate03_baseline.sh
   ```

3. **Stop exactly one task.** Use a full task ARN from the baseline. The script re-checks live 2/2 health, confirms the ARN is a running member of this service, and calls `ecs stop-task` once. The stop was issued at 01:26:02Z with stop code `UserInitiated`.

   ```bash
   export TASK_ARN='arn:aws:ecs:REGION:ACCOUNT:task/CLUSTER_ID/TASK_ID'
   export ACK_STOP_TASK=yes
   bash scripts/gate03_stop_one.sh
   ```

4. **Observe the service heal itself.** The observer polls service counts and target states into a CSV timeline, captures scheduler events, and runs smoke tests after it stabilizes. Then compare task ARNs against the baseline. Result: the replacement started about 24 seconds after the stop, both targets were healthy again at 01:27:16Z, running returned to 2 at 01:27:30Z, and the compare passed with exactly one task replaced.

   ```bash
   bash scripts/gate03_observe.sh
   export BASELINE_TASKS_FILE='evidence/gate03/baseline-20261207T012442Z/task-arns.json'
   bash scripts/gate03_compare.sh
   ```

5. **Collect the diagnostics.** Service details, target health, running and stopped task metadata, events, and CloudWatch log stream metadata. Service events explain why the replacement launched, and the stopped reason explains why the original task ended.

   ```bash
   bash scripts/gate03_collect.sh
   aws logs tail "$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" --query 'Stacks[0].Outputs[?OutputKey==`LogGroupName`].OutputValue | [0]' --output text)" --since 30m --region "$AWS_REGION"
   ```

6. **Prove the readiness contract locally.** This runs a local container whose COBOL path does not exist and changes nothing in ECS. Result: `/health` 200 and `/ready` 503 on port 8099.

   ```bash
   bash scripts/gate03_local_readiness.sh
   ```

7. **Write the incident report.** [`evidence/gate03/INCIDENT_REPORT.md`](evidence/gate03/INCIDENT_REPORT.md) records the timestamps, counts, target states, task ID suffixes, screenshots, logs, the engineering explanation, and the endpoint results.

8. **Clean up.** See [Teardown](#teardown).

---

## **Artifacts**

### **Submission checklist**

| **Item**                                                      | Evidence                                                   | Result                                                                                                     |
| ------------------------------------------------------------- | ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| **Correct account and region, baseline PASS**                 | `01-sts-identity.txt`, `02-baseline-output.txt`            | PASS ([report §1–2](evidence/gate03/INCIDENT_REPORT.md#1-identification))                                  |
| **Desired 2, running 2, two healthy targets before the stop** | Baseline directory                                         | 2/2/0, 2/2 healthy ([report §2](evidence/gate03/INCIDENT_REPORT.md#2-baseline-before-the-controlled-stop)) |
| **One controlled stop recorded**                              | `03-stop-output.txt`, `stop-20261207T012559Z.json`         | One `stop-task` ([report §3](evidence/gate03/INCIDENT_REPORT.md#3-controlled-failure-injection))           |
| **Poll timeline and ECS service events**                      | `observe-20261207T012612Z/`                                | Recorded ([report §4](evidence/gate03/INCIDENT_REPORT.md#4-observed-recovery-timeline))                    |
| **New task ARN compared to the pre-stop ARN**                 | `05-compare-output.txt`                                    | PASS ([report §5](evidence/gate03/INCIDENT_REPORT.md#5-replacement-proof))                                 |
| **ECS back to 2/2 with two healthy targets**                  | Observe timeline                                           | Steady state at 01:27:30Z, about 88 seconds after the stop                                                 |
| **Interest, loan, and transfer requests still pass**          | `08-post-recovery-endpoints.txt`                           | All HTTP 200 ([report §6](evidence/gate03/INCIDENT_REPORT.md#6-post-recovery-verification))                |
| **Local `/health=200`, `/ready=503`**                         | `local-readiness.txt`                                      | Shown ([report §7](evidence/gate03/INCIDENT_REPORT.md#7-local-readiness-contract-demonstration-step-5))    |
| **Incident report with screenshots**                          | [`INCIDENT_REPORT.md`](evidence/gate03/INCIDENT_REPORT.md) | Completed, 13 screenshots                                                                                  |
| **Cleanup evidence**                                          | `10-cleanup.txt`                                           | Environment deleted ([report §9](evidence/gate03/INCIDENT_REPORT.md#9-cleanup))                            |

### **Recovery timeline**

```text
utc_timestamp,desired,running,pending,targets_total,targets_healthy,target_states
2026-12-07T01:26:16Z,2,1,0,2,2,healthy+healthy
2026-12-07T01:26:31Z,2,1,1,2,1,draining+healthy
2026-12-07T01:26:46Z,2,1,1,2,1,draining+healthy
2026-12-07T01:27:01Z,2,1,1,2,1,draining+healthy
2026-12-07T01:27:16Z,2,1,1,3,2,draining+healthy+healthy
2026-12-07T01:27:30Z,2,2,0,3,2,draining+healthy+healthy
```

### **Screenshots**

All screenshots are from us-east-1 and redacted.

#### **01: Baseline, ECS service with 2 running**

![ECS service with 2 running and 0 pending tasks before the stop](docs/images/01-baseline-ecs-2-running.jpg)

#### **02: Baseline, target group with 2 healthy targets**

![Target group with two healthy targets, one per AZ](docs/images/02-baseline-target-group-2-healthy.jpg)

#### **03: During the stop, task deactivating**

![The stopped task in DEACTIVATING state with its stopped reason](docs/images/03-during-stopped-task-deactivating.jpg)

#### **04: After recovery, replacement task running**

![Replacement task running alongside the retained task](docs/images/04-after-replacement-task-running.jpg)

#### **05: ECS service events for the replacement**

![ECS service events: target deregistered, draining, replacement started, target registered, steady state](docs/images/05-ecs-service-events-replacement.jpg)

#### **06: Target group with the old target draining and 2 healthy**

![Target group with the old target draining and two healthy targets](docs/images/06-after-target-group-draining-plus-2-healthy.jpg)

#### **07: CloudWatch logs from the replacement task**

![CloudWatch log events from the replacement task](docs/images/07-cloudwatch-replacement-task-logs.jpg)

#### **08–13: Cleanup**

| **Screenshot**                                                                                     | Shows                                                 |
| -------------------------------------------------------------------------------------------------- | ----------------------------------------------------- |
| **[`08-cleanup-cloudformation-no-stack.jpg`](docs/images/08-cleanup-cloudformation-no-stack.jpg)** | CloudFormation: no active stack matching `seir-lab02` |
| **[`09-cleanup-ecs-no-clusters.jpg`](docs/images/09-cleanup-ecs-no-clusters.jpg)**                 | ECS: Clusters (0)                                     |
| **[`10-cleanup-no-nat-gateways.jpg`](docs/images/10-cleanup-no-nat-gateways.jpg)**                 | VPC: no NAT gateways                                  |
| **[`11-cleanup-no-elastic-ips.jpg`](docs/images/11-cleanup-no-elastic-ips.jpg)**                   | EC2: no Elastic IP addresses in the Region            |
| **[`12-cleanup-no-load-balancers.jpg`](docs/images/12-cleanup-no-load-balancers.jpg)**             | EC2: no load balancers                                |
| **[`13-cleanup-ecr-no-lab-repo.jpg`](docs/images/13-cleanup-ecr-no-lab-repo.jpg)**                 | ECR: filter `seir-lab02` returns no matches           |

---

## **Teardown**

Cleanup ran on 2026-12-07 from 01:30:12Z to 01:39:59Z and exited 0.

1. **Delete the stack and the dedicated ECR repository.** The inherited Gate 02 cleanup deletes the entire named ECR repository as well as the stack, so use it only with a dedicated lab repository.

   ```bash
   ACK_DELETE=yes bash scripts/cleanup.sh 2>&1 | tee evidence/gate03/10-cleanup.txt
   ```

2. **Confirm nothing billable is left.** The CLI check returned stack `does not exist` and ECR `RepositoryNotFoundException`, with no cluster, lab VPC, NAT gateway, Elastic IP, load balancer, or log group. Console screenshots 08–13 show the same.

3. **Stop the local readiness container** if it is still running. It was started for Step 5 only.

---

## **Lessons Learned**

**a. Relevance to the customer.**

- **Self-healing is measurable.** ECS started a replacement about 24 seconds after the stop and was fully healthy after about 88 seconds, with no change by an operator.
- **Capacity dips during recovery.** For about a minute only one target was healthy. A customer service sized at exactly two tasks has no spare capacity while one is replaced.
- **AZ spread is preserved.** ECS launched the replacement in the same AZ as the stopped task, so the service stayed across both zones.
- **Prove recovery with several signals.** `runningCount`, target health, task ARNs, and working API calls together prove recovery. Any one of them alone can mislead.

**b. Struggles.**

- **Stack already gone.** Gate 02 had been cleaned up the same day, so the stack had to be redeployed and verified before the baseline could pass.
- **Missed target states.** The observer polls every 10 seconds, which took about 15 seconds each with API time. It caught `draining`, but the short `initial` state fell between polls.
- **Choosing the task ARN.** The stop script accepts only a full ARN of a running task in this service, so the ARN had to come from a fresh baseline.
- **Redaction.** Task ARNs include the account ID, so ARNs in the report and screenshots had to be redacted.

**c. Teardown and savings.** The redeployed stack existed from about 01:15 to 01:40 UTC, roughly 25 minutes, so the NAT gateway, ALB, Elastic IP, and two Fargate tasks billed for less than half an hour. Cleanup was verified from the CLI and in six console screenshots. The one challenge was that an unrelated older ECR repository exists in the account, so the ECR screenshot used a `seir-lab02` filter to show only the lab repository was gone.

---

## **References**

### **AWS documentation**

- [**Amazon ECS services**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ecs_services.html): how the service scheduler replaces a task that stops.
- [**Viewing Amazon ECS service event messages**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-event-messages.html): reading the service event log.
- [**Troubleshooting service load balancers in Amazon ECS**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/troubleshoot-service-load-balancers.html): tasks stopped because the load balancer reports them unhealthy.
- [**Optimize load balancer health check parameters for Amazon ECS**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/load-balancer-healthcheck.html): health check interval, thresholds, and the `/ready` check.

### **GitHub repositories**

- [**BalericaAI/SEIR-Foundations `module3/lesson2_cobol/gate03`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/lesson2_cobol/gate03): course starter package.

---

## **Troubleshooting**

### **a. Programs that failed during the lab**

| **Symptom**                                            | Cause and fix                                                                                                                                                                           |
| ------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`BASELINE FAIL`**                                    | The service is not at desired 2, running 2, with two healthy targets. Fix Gate 02 first. Never inject a failure into an already-unhealthy service                                       |
| **`STOP: ... not a RUNNING task of this ECS service`** | The ARN came from another cluster or account, or from a stale baseline. Rerun the baseline and copy a fresh full ARN                                                                    |
| **Observe reports `NOT RECOVERED after 48 polls`**     | Check `service-events.json` for image-pull or capacity errors, then rerun with `MAX_POLLS=96`. With no replacement at all, check quotas, subnet IPs, the execution role, and ECR access |
| **Compare fails with two changed tasks**               | A deployment, scaling event, or second stop happened in the window. Restore a clean 2/2 baseline and redo the exercise with exactly one stop                                            |
| **`stopped-tasks.json` is empty in collect**           | ECS keeps stopped tasks visible only briefly. Use the service events and the observe timeline instead                                                                                   |
| **Step 5 `permission denied ... docker.sock`**         | Add your user to the `docker` group or run with `sudo`                                                                                                                                  |
| **Step 5 `STOP: cannot find the Gate 02 application`** | Point `APP_DIR` at the folder that holds the Gate 02 `Dockerfile`                                                                                                                       |

### **b. Misconfiguration and version differences**

- **Target stays `initial` for a long time.** Health checks are warming up: a 20-second interval, two required passes, and a 60-second grace period.
- **`AccessDenied` on `ecs:StopTask`.** The sandbox role lacks that one permission. Ask the instructor. Do not widen IAM yourself.
- **Single NAT gateway.** The two-AZ, one-NAT topology is not fully AZ independent. A NAT failure in its AZ can cut egress for tasks in the other AZ.
- **Do not set `desiredCount` to 0.** That tests scaling, not failure recovery.

### **c. Commands used to troubleshoot**

| **Purpose**                   | Command                                                                                     |
| ----------------------------- | ------------------------------------------------------------------------------------------- |
| **Which account is active**   | `aws sts get-caller-identity`                                                               |
| **Service counts and events** | `aws ecs describe-services --cluster <cluster> --services <service> --region "$AWS_REGION"` |
| **Why a task stopped**        | `aws ecs describe-tasks --cluster <cluster> --tasks <task-arn> --region "$AWS_REGION"`      |
| **Target states**             | `aws elbv2 describe-target-health --target-group-arn <arn> --region "$AWS_REGION"`          |
| **Recent application logs**   | `aws logs tail <log-group> --since 30m --region "$AWS_REGION"`                              |
| **Longer observation**        | `MAX_POLLS=96 POLL_INTERVAL=10 bash scripts/gate03_observe.sh`                              |

---

## **Author and Contributors**

| **Role**           | **Name**                                         |
| ------------------ | ------------------------------------------------ |
| **Author**         | T.I.Q.S.                                         |
| **Group Leader**   | John Sweeney                                     |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack         |
| **Cloud Platform** | AWS                                              |
| **Lab**            | Module 3 / Lab 02 / Gate 03                      |
| **Project**        | ECS desired-state recovery and incident response |
| **Version**        | 1.0                                              |
| **Last Updated**   | December 20, 2026                                |

**Contributors:**

- **T.I.Q.S.:** redeploy, controlled failure, observation, incident report, cleanup, redaction, and this record.
- **SEIR Foundations instructors:** lab design, starter package, grading rubric in [`GATE03_INSTRUCTOR.md`](GATE03_INSTRUCTOR.md), and acceptance criteria.
