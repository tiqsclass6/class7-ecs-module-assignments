# **SEIR Module 3 / Lab 02: COBOL as an Always-On Financial Service on Amazon ECS Fargate**

> Turn the Lab 01 idea (run COBOL once in an ECS task) into a stateless GnuCOBOL-backed HTTP service. An ECS **service** keeps two Fargate tasks running behind an Application Load Balancer, replaces a task when it fails, and only sends traffic to a task once a readiness check proves the COBOL engine works.

![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Lab%2002-1F6FEB?style=for-the-badge)
![AWS ECS Fargate](https://img.shields.io/badge/AWS-ECS%20Fargate-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)
![CloudFormation](https://img.shields.io/badge/IaC-CloudFormation-FF4F8B?style=for-the-badge&logo=amazonaws&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-linux%2Famd64-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![GnuCOBOL](https://img.shields.io/badge/GnuCOBOL-HTTP%20service-1F4E79?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3%20stdlib-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Bash](https://img.shields.io/badge/Bash-Git%20Bash%20%2F%20MSYS2-4EAA25?style=for-the-badge&logo=gnubash&logoColor=white)
![Failure exercise](https://img.shields.io/badge/failure%20exercise-recovered%20in%2056s-2EA043?style=for-the-badge)

---

## **Lab Overview**

**Outcome:** a stateless COBOL-backed HTTP application, managed by an ECS **service** that maintains two running tasks behind an Application Load Balancer.

**Scope:** synthetic financial calculations only. There are no real banking operations, balances, customer data, authentication, RDS, AgentCore or production integrations. The transfer endpoint **never moves money**.

**Runbook:** [**docs/RUNBOOK.md**](docs/RUNBOOK.md) is the full step-by-step walkthrough, from local tests to cleanup, with exact commands, expected output, where every piece of evidence comes from, and troubleshooting. This README is the summary.

---

### **Architecture**

```text
Student IP /32
      |
      v
Internet-facing ALB (HTTP port 80, IP-restricted, no TLS)
      |
      v
Target group (type: ip; GET /ready)
      |
  +---+----------------------------------+
  |   |                                  |
  v   v                                  v
ECS Task A                          ECS Task B
(private subnet AZ1)                (private subnet AZ2)
HTTP adapter -> GnuCOBOL            HTTP adapter -> GnuCOBOL
  |                                      |
  +----------- CloudWatch Logs -----------+

ECR --> ECS execution role --> task image pulling
Private subnets --> NAT gateway --> outbound ECR/Logs connectivity
```

The ALB sits in two public subnets. The ECS tasks run in private subnets with no public IPs, and the task security group allows port 8080 only from the ALB's security group. The NAT gateway exists only so the private Fargate tasks can pull images from ECR and send logs. This is a teaching design, not a cost-optimized production architecture.

Each request runs a new `financial` COBOL process through the Python adapter (`app/server.py`). `/health` only proves the Python process is alive; `/ready` runs a real COBOL calculation, and the ALB health check uses `/ready`.

---

### **Learning objectives**

1. Explain **run-task** versus **service / desired count**.
2. Compile a GnuCOBOL program into a Linux image with a Python HTTP adapter.
3. Push an immutable, version-tagged image to Amazon ECR.
4. Deploy an ALB, target group, private task networking and a two-task ECS Fargate service.
5. Explain the difference between `/health` (HTTP process) and `/ready` (actually invoking COBOL).
6. Validate functional results, task replacement, load-balancer health and CloudWatch records.
7. Remove all costly lab resources after testing.

---

### **Status**

| Stage                              | Status | Result                                                                      |
|------------------------------------|--------|-----------------------------------------------------------------------------|
| **Local unit tests and container** | Done   | 2 unit tests OK; `/ready`, interest, loan and transfer correct locally      |
| **Deploy (CloudFormation + ECR)**  | Done   | Image `20261128012832`; service desired 2 / running 2                       |
| **Verify**                         | Done   | 2 healthy targets in 2 AZs; `/v1/info` split 6 / 6 across both tasks        |
| **Failure exercise**               | Done   | One task stopped; back to 2 healthy targets in 56 seconds, no manual fix    |
| **Incident report**                | Done   | 9-sentence summary on desired-state reconciliation, ALB health and recovery |
| **Teardown**                       | Done   | Stack, ECR repo, NAT gateway, Elastic IP and ALB confirmed gone             |

---

### **CloudFormation resources (28)**

The stack `seir-lab02-cobol` creates 28 resources. Deleting the stack removes all of them.

| Area                | Count  | Resources (logical IDs)                                                                                                                                      |
|---------------------|--------|--------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Networking**      | 15     | `VPC`, `InternetGateway`, `IGWAttachment`, 4 subnets (`PublicA`, `PublicB`, `PrivateA`, `PrivateB`), 2 route tables, 2 default routes, 4 subnet associations |
| **NAT**             | 2      | `NatEip` (Elastic IP), `NatGateway`                                                                                                                          |
| **Security groups** | 2      | `AlbSg` (port 80 from `AllowedCidr` only), `TaskSg` (port 8080 from `AlbSg` only)                                                                            |
| **Load balancing**  | 3      | `ALB`, `Listener` (HTTP 80), `TargetGroup` (type `ip`, health check `GET /ready`)                                                                            |
| **ECS**             | 3      | `Cluster`, `TaskDefinition`, `Service` (desired count 2, Fargate)                                                                                            |
| **IAM**             | 1      | `ExecutionRole` (pull from ECR, write logs)                                                                                                                  |
| **Logging**         | 2      | `LogsKey` (KMS key), `Logs` (encrypted log group)                                                                                                            |
| **Total**           | **28** | All created by `infra/lab02.yaml`; the ECR repository is created separately by `deploy.sh`                                                                   |

---

## **Lab Requirements**

| Item                        | Used? | Version / notes                                                                                             |
|-----------------------------|-------|-------------------------------------------------------------------------------------------------------------|
| **Terraform**               | No    | The infrastructure is **CloudFormation** (`infra/lab02.yaml`), even though the parent folder says Terraform |
| **AWS Console**             | Yes   | ECS, EC2 (target groups), CloudWatch Logs, ECR and CloudFormation, for evidence screenshots                 |
| **Python**                  | Yes   | 3.15.2. Adapter, unit tests and failure-exercise scripts use the standard library only                      |
| **AWS CLI**                 | Yes   | v2 (2.42.7), configured for the lab sandbox account (`aws sts get-caller-identity`)                         |
| **Jenkins**                 | No    | Not used                                                                                                    |
| **Git**                     | Yes   | 2.56.0, plus Git Bash / MSYS2 UCRT64 as the shell on Windows                                                |
| **Docker**                  | Yes   | Docker Desktop 29.9.3 with Linux containers; the image is always built for `linux/amd64`                    |
| **GCP Console**             | No    | Not used                                                                                                    |
| **Google SDK (gcloud CLI)** | No    | Not used                                                                                                    |
| **GnuCOBOL**                | Yes   | Installed only inside the Docker build stage (`cobc -x -free`); nothing to install locally                  |

You also need:

- An AWS student sandbox account in a region with Fargate, ECS, ECR and ALB (this run used `us-east-1`).
- Permissions for CloudFormation, VPC/EC2 networking, NAT gateway, IAM role creation and `iam:PassRole`, ECS, ECR, ALB, CloudWatch Logs, KMS and the ECS service-linked role. In a restricted organization, ask the instructor for an approved deployment role.
- Your current **public IPv4 address as a /32** for the ALB allowlist (from `curl -s https://checkip.amazonaws.com`, with any VPN turned off). Never `0.0.0.0/0`; both `deploy.sh` and the template refuse it.
- Quota for one NAT gateway, one ALB, two Fargate tasks and an Elastic IP.

**Cost warning:** the NAT gateway and ALB bill by the hour and by data processed, and both Fargate tasks bill for compute, for as long as the stack exists. Use a sandbox budget and delete the stack promptly.

**Security warning:** the training ALB intentionally uses **HTTP**, not TLS. It is CIDR-restricted, but traffic is unencrypted. Use only synthetic data. HTTPS/ACM, authentication, WAF and service authorization belong to the later hardening lab.

---

## **Project Structure**

```text
seir_lab02_cobol_ecs/
├── .vscode/
│   └── settings.json                                # YAML extension tags for CloudFormation (!Ref, !GetAtt, !Sub...)
├── app/
│   └── server.py                                    # Python HTTP adapter: validation, /health, /ready, /v1/* endpoints
├── cobol/
│   └── financial.cbl                                # GnuCOBOL calculator: INTEREST, LOAN, TRANSFER
├── docs/
│   ├── images/                                      # Console screenshots (account ID blurred)
│   │   ├── 01_service_desired_2.png                 # ECS service at desired 2 / running 2
│   │   ├── 02_targets_healthy.png                   # Two healthy IP targets in two AZs
│   │   ├── 03_tasks_by_az.png                       # Both tasks with AZ and private IP
│   │   ├── 04_cloudwatch_logs.png                   # Adapter log records in CloudWatch
│   │   ├── 05_ecr_image.png                         # Pushed image in ECR
│   │   ├── 06_failure_baseline.png                  # Both targets healthy before the stop
│   │   ├── 07_stopped_task_reason.png               # Stopped task deactivating
│   │   ├── 07_stopped_task_reason_pt2.png           # Stopped task details with its stopped reason
│   │   ├── 08_replacement_starting.png              # Replacement task next to the old task
│   │   ├── 08_replacement_starting_pt2.png          # New IP healthy, old IP draining
│   │   ├── 09_recovered.png                         # Service back to 2 / 2
│   │   ├── 10_service_events.png                    # Service events during recovery
│   │   ├── 11_stopped_task_exit_137.png             # Stopped task reached STOPPED
│   │   ├── 11_stopped_task_exit_137_pt2.png         # Stopped task details, exit code 137
│   │   ├── 12_cleanup_stack_deleted.png             # CloudFormation stack DELETE_COMPLETE
│   │   └── README.md                                # Screenshot index
│   └── RUNBOOK.md                                   # Step-by-step walkthrough of the whole lab
├── evidence/
│   ├── 01_local_endpoints.txt                       # Local container endpoint responses
│   ├── 01_unit_tests.txt                            # Unit test output
│   ├── 03_deploy.txt                                # deploy.sh output: build, ECR push, stack outputs
│   ├── 04_ecr.txt                                   # Images in the ECR repository
│   ├── 04_logs.txt                                  # CloudWatch adapter request records
│   ├── 04_tasks.txt                                 # Both tasks with status, AZ and private IP
│   ├── 04_verify.txt                                # verify.sh: counts, target health, endpoint calls
│   ├── 07_cleanup.txt                               # cleanup.sh output
│   ├── 07_cleanup_verified.txt                      # Proof that no lab resources remain
│   └── README.md                                    # Submission evidence index
├── failure/
│   ├── evidence/
│   │   ├── incident_report.md                       # Incident report: summary, timeline, events
│   │   ├── state.json                               # Values passed between the step scripts
│   │   ├── step1_healthy_targets.json               # Healthy baseline before the stop
│   │   ├── step1_healthy_targets.txt                # Same baseline as a readable table
│   │   ├── step2_stop_task.json                     # stop-task request, stopped task and survivor
│   │   ├── step3_stop_reason_and_events.json        # Stop code, stopped reason, first service events
│   │   ├── step3_stopped_task_final.json            # Final STOPPED status and exit code 137
│   │   ├── step4_replacement_and_registration.json  # Replacement task and target timeline
│   │   ├── step5_steady_state.json                  # Recovered snapshot and recovery time
│   │   ├── step5_steady_state.txt                   # Same snapshot as a readable table
│   │   └── step6_ready_and_interest.json            # Post-recovery /ready, /v1/interest, /v1/info
│   └── tests/
│       ├── common.py                                # Shared AWS CLI, HTTP, evidence and state helpers
│       ├── README.md                                # How the failure-exercise scripts work
│       ├── run_failure_exercise.py                  # Runs steps 1-7 in order
│       ├── step1_save_healthy_targets.py            # 1. Record the healthy baseline
│       ├── step2_stop_one_task.py                   # 2. Stop one running service task
│       ├── step3_observe_stop_reason_and_events.py  # 3. Stop reason and service events
│       ├── step4_observe_replacement_and_registration.py  # 4. Replacement task and target registration
│       ├── step5_wait_for_steady_state.py           # 5. Wait for 2 running tasks, 2 healthy targets
│       ├── step6_query_ready_and_interest.py        # 6. Query /ready and /v1/interest through the ALB
│       ├── step7_write_incident_report.py           # 7. Write incident_report.md
│       └── test_adapter.py                          # Offline unit tests for adapter input validation
├── infra/
│   └── lab02.yaml                                   # CloudFormation template: 28 resources (VPC, NAT, ALB, ECS, IAM, logs, KMS)
├── scripts/
│   ├── cleanup.sh                                   # Deletes the stack and the ECR repository
│   ├── deploy.sh                                    # ECR repo, build, push timestamped tag, CloudFormation deploy
│   └── verify.sh                                    # Service counts, target health, endpoint calls, /v1/info x12
├── .gitignore                                       # Secrets, caches, zips, CLAUDE.md and evidence archives
├── Dockerfile                                       # Two-stage build: compile COBOL, then slim non-root runtime
└── README.md                                        # This file
```

Folders are listed first, then files, each in alphabetical order (ignoring case). Files excluded by `.gitignore` (`CLAUDE.md`, `failure/*.zip`, `__pycache__/` and archived `failure/evidence_*/` runs) aren't part of the repository and aren't shown.

---

## **Steps to Complete This Lab**

The commands below are the short version. [**docs/RUNBOOK.md**](docs/RUNBOOK.md) has every step with the expected output and the evidence file each one saves.

---

### **Step 1: Run the local tests and container**

```bash
cd seir_lab02_cobol_ecs
mkdir -p evidence
python -m unittest discover -s failure/tests -v

docker build --platform linux/amd64 -t seir-cobol-lab02:local .
docker run --rm --platform linux/amd64 -p 127.0.0.1:8080:8080 seir-cobol-lab02:local
```

`docker run` prints nothing until requests arrive; that means it's listening. In a second terminal:

```bash
curl -s http://127.0.0.1:8080/ready
curl -s -H 'Content-Type: application/json' \
  -d '{"principal":"1000.00","annual_rate_percent":"5.00","years":2}' \
  http://127.0.0.1:8080/v1/interest
curl -s -H 'Content-Type: application/json' \
  -d '{"principal":"1200.00","annual_rate_percent":"0.00","months":12}' \
  http://127.0.0.1:8080/v1/loan-payment
curl -s -H 'Content-Type: application/json' \
  -d '{"amount":"250.00","available_balance":"500.00"}' \
  http://127.0.0.1:8080/v1/transfer/validate
```

Expected (field order may vary):

```json
{"status":"ready"}
{"interest":"100.00","total":"1100.00","currency":"USD","method":"simple"}
{"monthly_payment":"100.00","currency":"USD"}
{"decision":"APPROVED","posted":false}
```

The adapter validates every amount; the GnuCOBOL code does the calculation.

---

### **Step 2: Select the account, region and allowlisted IP**

```bash
curl -s https://checkip.amazonaws.com      # VPN off
export AWS_REGION=us-east-1
export STACK_NAME=seir-lab02-cobol
export ECR_REPO=seir-lab02-cobol
export ALLOWED_CIDR='203.0.113.10/32'      # replace with your own public IP
aws sts get-caller-identity
```

---

### **Step 3: Deploy**

```bash
bash scripts/deploy.sh 2>&1 | tee evidence/03_deploy.txt
```

The script creates the ECR repository if needed, builds a new `linux/amd64` image, pushes it with a timestamp tag, and deploys `infra/lab02.yaml`. CloudFormation then creates the stack's 28 resources (see [**CloudFormation resources**](#cloudformation-resources-28)): the networking, NAT gateway, ALB, target group, execution role, KMS-encrypted log group, ECS cluster, task definition and two-task service. Stack completion does not guarantee both targets are healthy yet, so verify next. Re-running `deploy.sh` rolls out a new image and task definition.

---

### **Step 4: Verify**

```bash
bash scripts/verify.sh 2>&1 | tee evidence/04_verify.txt
```

It prints the service counts and target health, calls `/ready` and the three financial endpoints through the ALB, and calls `/v1/info` 12 times to show both tasks answering. Then capture console evidence: the service at desired 2 / running 2, two healthy IP targets, both tasks with their AZ and IP, the adapter's CloudWatch log records, and the pushed ECR image tag.

---

### **Step 5: Failure exercise (instructor-approved sandbox)**

1. Save a screenshot of both healthy targets.
2. Stop one *running* service task (do **not** delete the service).
3. Observe the stopped reason and the ECS service events.
4. Observe the replacement task starting and its target registering.
5. Wait until desired 2 / running 2 with both targets healthy again.
6. Query `/ready` and `/v1/interest` again.
7. Write a 5-10 sentence incident report on **desired-state reconciliation**, ALB health and recovery.

The scripts in [**failure/tests/**](failure/tests/README.md) automate all seven steps and save the evidence:

```bash
python failure/tests/run_failure_exercise.py       # asks you to type STOP first
python failure/tests/step7_write_incident_report.py --summary-file my_summary.txt
```

**Extra failure (instructor only):** a deliberately broken image where the COBOL binary can't run. `/health` still returns 200 but `/ready` returns 503, so the ALB marks the target unhealthy until the known-good image is restored.

---

### **Step 6: Clean up (required)**

See [**Teardown**](#teardown) below.

---

### **Submission checklist**

- [x] Local Docker and GnuCOBOL application responds successfully.
- [x] Image present in Amazon ECR.
- [x] ECS desired and running count show 2.
- [x] Two healthy target-group IPs across AZs.
- [x] Interest, loan and transfer validation responses documented.
- [x] Screenshots of one intentionally stopped task and its replacement.
- [x] CloudWatch log evidence and 5-10 sentence incident report.
- [x] Cleanup confirmation.

---

## **Artifacts and Screenshots**

The text evidence and incident report come from the run on **2026-11-28 (UTC)**. The console screenshots were captured during the earlier complete run on **2026-11-15**, which used the same template and steps; their task IDs and IPs therefore differ from the text evidence. The AWS account ID is blurred in every screenshot and replaced with `XXXXXXXXXXXX` in every text file.

- [**evidence/README.md**](evidence/README.md): index of all submission evidence.
- [**failure/evidence/incident_report.md**](failure/evidence/incident_report.md): incident report with timeline and service events.
- [**docs/images/README.md**](docs/images/README.md): what each screenshot shows.

---

### **Key results (2026-11-28 run)**

| Check                         | Result                                                               | Evidence                                                      |
|-------------------------------|----------------------------------------------------------------------|---------------------------------------------------------------|
| **Unit tests**                | 2 tests, `OK`                                                        | [**01_unit_tests.txt**](evidence/01_unit_tests.txt)           |
| **Local endpoints**           | `ready`; interest 100.00 / total 1100.00; payment 100.00; `APPROVED` | [**01_local_endpoints.txt**](evidence/01_local_endpoints.txt) |
| **Service counts**            | desired 2, running 2, pending 0                                      | [**04_verify.txt**](evidence/04_verify.txt)                   |
| **Target health**             | 10.72.12.201 (us-east-1b) and 10.72.11.148 (us-east-1a) healthy      | [**04_tasks.txt**](evidence/04_tasks.txt)                     |
| **Endpoints through the ALB** | Same correct values as local; transfer `posted: false`               | [**04_verify.txt**](evidence/04_verify.txt)                   |
| **`GET /v1/info` x12**        | 6 calls to each task                                                 | [**04_verify.txt**](evidence/04_verify.txt)                   |
| **CloudWatch request logs**   | 15 request records across both task log streams                      | [**04_logs.txt**](evidence/04_logs.txt)                       |
| **ECR image**                 | Tag `20261128012832` (image index, image and attestation)            | [**04_ecr.txt**](evidence/04_ecr.txt)                         |

---

### **Failure exercise timeline (2026-11-28 run)**

| Since stop | Time (UTC) | Event                                                                       |
|------------|------------|-----------------------------------------------------------------------------|
| **0s**     | 01:47:51   | Task `5aaa2fcb...` (us-east-1b, 10.72.12.201) stopped, code `UserInitiated` |
| **3s**     | 01:47:54   | ECS started replacement task `848bdf72...`                                  |
| **12s**    | 01:48:03   | Old target deregistered and draining                                        |
| **41s**    | 01:48:32   | Replacement target registered (10.72.12.164, us-east-1b)                    |
| **45s**    | 01:48:36   | Replacement task `RUNNING`                                                  |
| **56s**    | 01:48:47   | Replacement healthy: desired 2 / running 2 / 2 healthy targets              |
| **1m 14s** | 01:49:05   | `/ready` and `/v1/interest` correct through the ALB                         |
| **6m 38s** | 01:54:29   | Old task `STOPPED` after draining, container exit code 137                  |

The surviving task `7383597e...` in us-east-1a stayed healthy throughout, so the service ran at half capacity rather than going down.

---

### **Deploy and verify**

#### **01: ECS service at desired 2 / running 2**

![Screenshot 01: ECS service with desired 2 / running 2](docs/images/01_service_desired_2.png)

#### **02: Two healthy IP targets in two AZs**

![Screenshot 02: two healthy IP targets in two AZs](docs/images/02_targets_healthy.png)

#### **03: Both tasks with their AZ and private IP**

![Screenshot 03: both tasks with AZ and private IP](docs/images/03_tasks_by_az.png)

#### **04: Adapter log records in CloudWatch**

![Screenshot 04: adapter request log lines in CloudWatch](docs/images/04_cloudwatch_logs.png)

#### **05: Pushed image in ECR**

![Screenshot 05: pushed image tag in ECR](docs/images/05_ecr_image.png)

---

### **Failure exercise**

#### **06: Both targets healthy before the stop**

![Screenshot 06: both targets healthy before the stop](docs/images/06_failure_baseline.png)

#### **07: Stopped task deactivating, with its stopped reason**

![Screenshot 07: stopped task DEACTIVATING in the Tasks list](docs/images/07_stopped_task_reason.png)

![Screenshot 07 part 2: stopped task details with the stopped reason](docs/images/07_stopped_task_reason_pt2.png)

#### **08: Replacement task starting; new IP healthy, old IP draining**

![Screenshot 08: replacement task alongside the DEACTIVATING task](docs/images/08_replacement_starting.png)

![Screenshot 08 part 2: Targets tab with the new IP healthy and the old IP draining](docs/images/08_replacement_starting_pt2.png)

#### **09: Service recovered to 2 / 2**

![Screenshot 09: desired 2 / running 2 with the new IP healthy](docs/images/09_recovered.png)

#### **10: Service events during recovery**

![Screenshot 10: service events during recovery](docs/images/10_service_events.png)

#### **11: Stopped task reached STOPPED with exit code 137**

![Screenshot 11: stopped task STOPPED in the Tasks list](docs/images/11_stopped_task_exit_137.png)

![Screenshot 11 part 2: stopped task details with container exit code 137](docs/images/11_stopped_task_exit_137_pt2.png)

---

### **Cleanup**

#### **12: CloudFormation stack DELETE_COMPLETE**

![Screenshot 12: stack seir-lab02-cobol DELETE_COMPLETE](docs/images/12_cleanup_stack_deleted.png)

---

## **Teardown**

```bash
bash scripts/cleanup.sh 2>&1 | tee evidence/07_cleanup.txt    # type DELETE when asked
```

`cleanup.sh` deletes the CloudFormation stack, which removes all 28 of its resources, including the ECS service and tasks, ALB, target group, NAT gateway, Elastic IP, VPC, IAM role and log group. It then deletes the ECR repository **with `--force`**, including every image in it, so never reuse that repository for another module. Deleting the stack also schedules the stack's KMS log key for deletion after a 7-day waiting period.

Confirm nothing billable is left:

```bash
aws cloudformation describe-stacks --stack-name seir-lab02-cobol            # expect "does not exist"
aws ecr describe-repositories --repository-names seir-lab02-cobol          # expect RepositoryNotFoundException
aws ec2 describe-nat-gateways --filter Name=state,Values=pending,available --query 'NatGateways[].NatGatewayId'
aws ec2 describe-addresses --query 'Addresses[].AllocationId'
aws elbv2 describe-load-balancers --query 'LoadBalancers[].LoadBalancerName'
```

For the 2026-11-28 run, the stack was created at 01:29:27 UTC and deleted at 03:27:48 UTC. A final check in `us-east-1` found no stack, ECR repository, NAT gateway, Elastic IP, load balancer or ECS cluster; it is saved in [**07_cleanup_verified.txt**](evidence/07_cleanup_verified.txt).

---

## **Lessons Learned**

### **What is relatable to the user/customer?**

- **Legacy code can be modernized without being rewritten.** The COBOL program is unchanged business logic; a thin adapter turns it into a stateless HTTP service that runs on managed containers.
- **A service heals itself.** Stopping a task didn't cause an outage. ECS saw 1 running task against a desired count of 2 and replaced it, and the ALB kept serving from the surviving task. Recovery took 56 seconds with no human action, which is the difference between a one-off `run-task` and an ECS service.
- **"Up" is not the same as "working."** `/health` only shows the web process is alive; `/ready` proves the COBOL engine can calculate. Using `/ready` for the ALB health check means a broken release never receives customer traffic.
- **Network isolation is cheap to get right.** The tasks have no public IPs, only the ALB can reach them, and only one allowlisted IP can reach the ALB.

---

### **What struggles did I have?**

- **Wrong public IP.** My VPN was on when I first checked my IP, so `ALLOWED_CIDR` held the VPN's exit address and the ALB would have blocked me without it. Fix: VPN off, then `checkip`.
- **Windows shell differences.** `python3` doesn't exist in my shell (it's `python`), and `tee` failed with "No such file or directory" until I ran `mkdir -p evidence`.
- **CLI output formats.** A `describe-stacks --output table` query failed with "Row should have 1 elements"; splitting it into two queries fixed it.
- **CloudWatch filters match whole words.** Filtering on `"/v1/"` returned nothing; `'?interest ?loan ?transfer ?info'` worked.
- **Port conflict.** `docker run` failed with "port is already allocated" because an older lab container still held 8080; `docker ps` and `docker stop` fixed it.
- **Recovery timing.** The replacement target can turn healthy within seconds of registering, faster than the scripts poll, so the scripts now use ECS's "registered" event to pin the time down. The old task takes about 7 minutes to reach `STOPPED` because of the 300-second deregistration delay, so step 3's wait had to be longer.
- **Moving the unit tests.** After moving `test_adapter.py` into `failure/tests/`, running it directly failed with `No module named 'app'` until the test added the repository root to its import path.
- **Sensitive data in evidence.** CLI output and console screenshots include the AWS account ID, so it is replaced in text files and blurred in screenshots before committing.

---

### **How did I save money, and were there challenges?**

- The NAT gateway and ALB bill by the hour, so I deployed, collected evidence, ran the failure exercise and tore down in one session instead of leaving the stack running.
- `cleanup.sh` deletes the whole stack plus the ECR repository and its images, so no storage charges linger.
- I confirmed with the CLI that no NAT gateway, Elastic IP or load balancer remained, because those are the resources that keep billing if a stack deletion fails partway.
- **Challenge:** re-running `cleanup.sh` after the repository was already gone prints a `RepositoryNotFoundException`. That's harmless, but it looks like a failure, so I checked each resource directly rather than trusting the output alone.
- **Challenge:** the KMS key isn't deleted immediately; AWS enforces a waiting period (7 days here) before it is removed.

---

## **References**

### **AWS documentation**

- [**Amazon ECS: Use an Application Load Balancer**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/alb.html)
- [**Amazon ECS services**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ecs_services.html)
- [**Fargate task networking**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html)
- [**Amazon ECS IAM roles**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/security-iam-roles.html)
- [**Amazon ECS task execution IAM role**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html)
- [**Amazon ECS stopped task errors**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/stopped-task-errors.html)
- [**ALB target group health checks**](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)
- [**ALB target groups (deregistration delay)**](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html)
- [**CloudWatch Logs filter pattern syntax**](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/FilterAndPatternSyntax.html)
- [**Amazon ECR: Getting started with the AWS CLI**](https://docs.aws.amazon.com/AmazonECR/latest/userguide/getting-started-cli.html)
- [**AWS::ECS::Service (CloudFormation)**](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/aws-resource-ecs-service.html)
- [**NAT gateways**](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html)
- [**Amazon VPC pricing (NAT gateway)**](https://aws.amazon.com/vpc/pricing/)

---

### **Other documentation**

- [**GnuCOBOL `cobc` compiler reference**](https://manpages.debian.org/unstable/gnucobol/cobc.1.en.html)
- [**Docker multi-platform builds**](https://docs.docker.com/build/building/multi-platform/)

### **Repositories**

- [**tiqsclass6/class7-ecs-module-assignments**](https://github.com/tiqsclass6/class7-ecs-module-assignments): the class ECS module assignments, including Lab 01 (run COBOL once as an ECS Fargate task).

---

## **Troubleshooting**

### **Commands I used to troubleshoot**

| Purpose                             | Command                                                                                                                             |
|-------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|
| **Find my real public IP**          | `curl -s https://checkip.amazonaws.com`                                                                                             |
| **Find what holds port 8080**       | `docker ps`, then `docker stop <name>`                                                                                              |
| **Service counts**                  | `aws ecs describe-services --cluster <cluster> --services <service> --query 'services[0].[desiredCount,runningCount,pendingCount]'` |
| **Service events**                  | `aws ecs describe-services ... --query 'services[0].events[:10].[createdAt,message]'`                                               |
| **Why a task stopped**              | `aws ecs describe-tasks --cluster <cluster> --tasks <id> --query 'tasks[0].[stopCode,stoppedReason,containers[0].exitCode]'`        |
| **Target health**                   | `aws elbv2 describe-target-health --target-group-arn <arn>`                                                                         |
| **Adapter logs**                    | `aws logs tail <log-group> --since 30m --filter-pattern '?interest ?loan ?transfer ?info'`                                          |
| **Stack errors**                    | `aws cloudformation describe-stack-events --stack-name seir-lab02-cobol`                                                            |
| **Windows line endings in scripts** | `sed -i 's/\r$//' scripts/*.sh`                                                                                                     |

### **What crashed or failed?**

| Symptom                                                         | Cause and fix                                                                             |
|-----------------------------------------------------------------|-------------------------------------------------------------------------------------------|
| **`Bind for 127.0.0.1:8080 failed: port is already allocated`** | An older lab container held the port; `docker stop` it and re-run                         |
| **`tee: evidence/...: No such file or directory`**              | `evidence/` didn't exist; `mkdir -p evidence` and re-run                                  |
| **`ModuleNotFoundError: No module named 'app'`**                | Test run directly from its folder; the test now adds the repository root to `sys.path`    |
| **Task exit code 137**                                          | Expected: the adapter has no SIGTERM handler, so ECS sends SIGKILL after the stop timeout |
| **`CannotPullContainerError`**                                  | Check the ECR image URI, execution-role permissions, NAT route, account and region        |
| **ECS tasks stuck `PENDING`**                                   | Fargate quotas, free subnet IPs, execution-role permissions, ECS service events           |
| **ALB says `unhealthy`**                                        | Check `/ready`, container port 8080, the ALB security group, target type `ip`, logs       |
| **`/health` works but `/ready` fails**                          | COBOL binary or libcob runtime problem, subprocess timeout, build output                  |
| **Browser cannot reach the ALB**                                | Your current public IP doesn't match `ALLOWED_CIDR` (VPN?); use HTTP port 80              |
| **Stack deletion blocked**                                      | ECS service and ENI removal take time; inspect the CloudFormation events                  |

### **Misconfiguration and version differences**

- **Terraform vs CloudFormation:** the parent folder is named `Terraform`, but this lab is CloudFormation only. There are no `.tf` files or Terraform provider versions involved.
- **`python` vs `python3`:** on Windows (Git Bash / MSYS2) the interpreter is `python`; the main lab instructions say `python3`.
- **Docker platform warnings:** the build prints two `FromPlatformFlagConstDisallowed` warnings. They're expected, because the Dockerfile pins `linux/amd64` for Fargate on purpose.
- **Untagged ECR entries:** Docker Desktop pushes an image index plus the image and a build attestation, so ECR shows two untagged rows beside the tag. That's normal.
- **AWS CLI `--output table`:** a `--query` that mixes a list and a single value fails in table output; split it into separate queries.

---

## **Author and Contributors**

| Field              | Value                                                  |
|--------------------|--------------------------------------------------------|
| **Author**         | T.I.Q.S.                                               |
| **Group Leader**   | John Sweeney                                           |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack               |
| **Cloud Platform** | AWS                                                    |
| **Lab**            | Lab 02                                                 |
| **Project**        | COBOL as an Always-On Financial Service on ECS Fargate |
| **Version**        | 1.0                                                    |
| **Last Updated**   | November 30, 2026                                      |

**Contributors:**

- **T.I.Q.S.**: deployment, verification, failure exercise, screenshots, incident report and teardown.
- **SEIR Foundations instructors**: lab design, starter code and template.
