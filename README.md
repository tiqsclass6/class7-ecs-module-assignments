# **SEIR Foundations — Module 3 / Lab 02 / Gate 02: COBOL + FastAPI on Amazon ECS Fargate**

> Push the validated Gate 01 image to Amazon ECR and run it as a two-task ECS Fargate service in private subnets behind an internet-facing Application Load Balancer that only your own IP can reach.

**![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Lab%2002%20Gate%2002-1F6FEB?style=for-the-badge)**
**![AWS ECS Fargate](https://img.shields.io/badge/AWS-ECS%20Fargate-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![CloudFormation](https://img.shields.io/badge/IaC-CloudFormation-FF4F8B?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![ALB](https://img.shields.io/badge/ALB-health%20check%20%2Fready-8C4FFF?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![Docker](https://img.shields.io/badge/Docker-linux%2Famd64-2496ED?style=for-the-badge&logo=docker&logoColor=white)**
**![GnuCOBOL](https://img.shields.io/badge/GnuCOBOL-FastAPI-005CA5?style=for-the-badge)**
**![Teardown](https://img.shields.io/badge/teardown-verified-2EA043?style=for-the-badge)**

---

## **Lab Overview**

**What the lab does.** The deploy script builds the Gate 01 image for `linux/amd64`, pushes it to an immutable ECR repository, and deploys `infra/lab02.yaml` with the image pinned by digest. CloudFormation creates the VPC, two public and two private subnets, one NAT gateway, the ALB, the ECS cluster and service, IAM, and CloudWatch logs.

```text
Public IPv4 /32 student workstation
          |
    HTTP port 80  [WARNING: no TLS]
          |
Internet-facing ALB (public subnet A + B)
    ALB SG: inbound TCP 80 ONLY from student's public /32
          |
    ALB target group (type ip; /ready == 200)
          |
  +-------+---------------------------+
  |                                   |
Private subnet A / AZ1       Private subnet B / AZ2
Fargate task A              Fargate task B
FastAPI :8080 -> GnuCOBOL   FastAPI :8080 -> GnuCOBOL
  |                                   |
  +---------- CloudWatch Logs --------+

ECR image via one shared NAT Gateway in public subnet A
Execution IAM role: AmazonECSTaskExecutionRolePolicy
```

**What it builds on.** [Gate 01](../seir_lab02_gate01/README.md) proved the image locally, including the broken-binary `/ready=503` experiment. Gate 03 later breaks this deployment on purpose to study recovery.

**Why it matters.** This is the first time the COBOL service runs as a long-lived, load-balanced cloud service. The ALB health check uses `/ready`, so a task whose COBOL is broken gets no traffic.

**Scope.** This is an instructional two-AZ deployment, not a fully AZ-resilient egress design. The single NAT gateway is an availability and cost trade-off. The ALB has no HTTPS, WAF, or user authentication, and it accepts synthetic examples only.

**What this gate teaches.**

1. Why the ALB is internet-facing while Fargate tasks have `AssignPublicIp: DISABLED`.
2. The difference between a task definition, a running task, and a long-running ECS service.
3. Why `TargetType: ip` is required for Fargate `awsvpc` networking.
4. Why the ALB `/ready` check measures the COBOL dependency rather than FastAPI process uptime.
5. Why private tasks need outbound networking to pull ECR images and write CloudWatch logs.
6. Why image digest pinning, the deployment circuit breaker, and desired count matter.
7. Why the NAT gateway and ALB keep billing even if no clients send requests.

**Course source.** [**SEIR-Foundations `module3/lesson2_cobol/gate02`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/lesson2_cobol/gate02). Jira reference M3-1. This package is not synced to Jira.

**Status.** Complete. Deployed in `us-east-1` on 2026-12-07 at 00:40 UTC as stack `seir-lab02-cobol`. Every evidence item passed, and cleanup finished at 01:04 UTC with no billable resources left.

---

## **Requirements**

| **Tool**             | Used for                                                                                                  |
| -------------------- | --------------------------------------------------------------------------------------------------------- |
| **AWS account**      | A disposable lab account with quota for two AZs, two Fargate tasks, one ALB, one NAT gateway, and one EIP |
| **AWS CLI v2**       | Identity checks, deploy, verify, evidence collection, and cleanup                                         |
| **AWS Console**      | Evidence screenshots: CloudFormation, ECS, EC2 target groups, ECR, and CloudWatch                         |
| **CloudFormation**   | `infra/lab02.yaml` owns every network, compute, IAM, and logging resource                                 |
| **Docker Desktop**   | `linux/amd64` image build and local re-validation                                                         |
| **Python 3**         | Local unit tests before deploy                                                                            |
| **Git and Git Bash** | Every command in this gate                                                                                |
| **curl**             | Public IP lookup and endpoint checks through the ALB                                                      |

IAM permissions needed: CloudFormation, EC2 and VPC (including NAT and EIP), ECR, ECS, `iam:CreateRole` and `iam:PassRole`, Elastic Load Balancing, and CloudWatch Logs. No Terraform is used.

---

## **Project Structure**

```text
seir_lab02_gate02/
├── app/
│   └── main.py                  FastAPI service (unchanged from Gate 01)
├── cobol/
│   └── finance.cbl              GnuCOBOL source (unchanged from Gate 01)
├── docs/
│   └── RUNBOOK.md               Start-to-finish checklist with expected output
├── evidence/
│   ├── 00-local-tests-and-smoke.txt ... 10-cleanup.txt
│   ├── EVIDENCE.md              Evidence index and network explanation
│   └── screenshots/             Redacted console screenshots 01-07
├── infra/
│   └── lab02.yaml               CloudFormation: VPC, NAT, ALB, ECS, IAM, logs
├── scripts/
│   ├── deploy.sh                Guardrails, ECR build and push, stack deploy by digest
│   ├── verify.sh                Service counts, target health, smoke through the ALB
│   ├── smoke.sh                 Six-endpoint smoke test
│   └── cleanup.sh               Deletes the stack and the dedicated ECR repository
├── tests/
│   └── test_api.py              Mocked HTTP contract tests
├── Dockerfile
├── README.md                    This file
├── requirements.txt
└── requirements-dev.txt
```

---

## **Steps Used to Complete This Lab**

The full checklist with exact commands for every evidence file is in [`docs/RUNBOOK.md`](docs/RUNBOOK.md). Run everything in Git Bash from the Gate 02 root, and create `evidence/screenshots` first.

1. **Re-validate locally.** Run the unit tests, build the image, and run the smoke test. Result: 9 tests passed and all six smoke lines matched.

   ```bash
   python3 -m pip install -r requirements-dev.txt
   python3 -m pytest tests/ -v
   docker build --platform linux/amd64 -t seir-cobol-lab02:gate02-local .
   docker run --rm --platform linux/amd64 -p 127.0.0.1:8080:8080 seir-cobol-lab02:gate02-local
   BASE=http://127.0.0.1:8080 bash scripts/smoke.sh
   ```

2. **Set the AWS context and acknowledgements.** The deploy script refuses to run without the Gate 01 and cost acknowledgements, and it rejects any allowlist that is not a public IPv4 `/32`. Never use `0.0.0.0/0`.

   ```bash
   export AWS_REGION=us-east-1
   export STACK_NAME=seir-lab02-cobol
   export ECR_REPO=seir-lab02-cobol
   export ALLOWED_CIDR='YOUR_REAL_PUBLIC_IPV4/32'
   export GATE01_VALIDATED=yes
   export ACK_COSTS=yes
   aws sts get-caller-identity
   ```

3. **Deploy.** The script verifies identity and acknowledgements, creates the immutable ECR repository, builds and pushes a timestamp-tagged image, resolves its digest, and deploys the stack with `ImageUri=repo@sha256:...`. `CREATE_COMPLETE` does not mean the targets are healthy, so verify separately.

   ```bash
   bash scripts/deploy.sh 2>&1 | tee evidence/03-deploy-output.log
   ```

4. **Verify.** Result: ECS desired 2 and running 2, two healthy IP targets in us-east-1a and us-east-1b, and all six endpoints returning HTTP 200 through the ALB.

   ```bash
   bash scripts/verify.sh
   ```

5. **Collect the evidence while the stack is running.** Runbook Step 5 has the command for each file. Take the console screenshots before cleanup, and write `evidence/EVIDENCE.md`.

6. **Clean up the same day.** The cleanup deletes the stack and every image in the named ECR repository. Never point `ECR_REPO` at a shared repository. Stack deletion took about 9 minutes.

   ```bash
   ACK_DELETE=yes bash scripts/cleanup.sh 2>&1 | tee evidence/10-cleanup.txt
   ```

7. **Redact the evidence.** Replace the account ID, IAM user ID and name, and public IP in every text file with `[REDACTED_ACCOUNT_ID]`, `[REDACTED_USER_ID]`, `[REDACTED_IAM_USER]`, and `[REDACTED_PUBLIC_IP]`. Cover the console header and every ARN in the screenshots with solid boxes, not blur. Then delete the unredacted originals. Runbook Step 7 has the `sed` command and the `grep` check.

---

## **Artifacts**

Collected 2026-12-06 local time, with the deploy at 2026-12-07T00:40Z. The account ID, IAM user ID and name, and the allowed public IP are redacted in every file and screenshot. The full index with the network and data-flow explanation is [`evidence/EVIDENCE.md`](evidence/EVIDENCE.md).

| **#**  | Evidence                          | File                                                                    | Result                                                                                                                                        |
| ------ | --------------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| **0**  | Local re-validation               | [`00-local-tests-and-smoke.txt`](evidence/00-local-tests-and-smoke.txt) | 9 tests passed, all six smoke lines match                                                                                                     |
| **1**  | `aws sts get-caller-identity`     | [`01-sts-identity.txt`](evidence/01-sts-identity.txt)                   | Lab account, IAM user `[REDACTED_IAM_USER]`                                                                                                   |
| **2**  | ECR image digest                  | [`02-ecr-image-digest.txt`](evidence/02-ecr-image-digest.txt)           | `sha256:800cd982f1b6440179db8533fb1aedf6e933db23a55caca52cba3c937bea8660`, immutable tags, scan on push. The task definition pins this digest |
| **3**  | Deploy output                     | [`03-deploy-output.log`](evidence/03-deploy-output.log)                 | Build, push, deploy by digest, stack outputs                                                                                                  |
| **4**  | CloudFormation status and outputs | [`04-cloudformation.txt`](evidence/04-cloudformation.txt)               | `CREATE_COMPLETE`, all resources listed                                                                                                       |
| **5**  | ECS service and task placement    | [`05-ecs-service-tasks.txt`](evidence/05-ecs-service-tasks.txt)         | 2/2. Task A in us-east-1a, task B in us-east-1b, `assignPublicIp=DISABLED`                                                                    |
| **6**  | Target group health               | [`06-target-health.txt`](evidence/06-target-health.txt)                 | `10.72.10.88` and `10.72.11.136` healthy. Type `ip`, health path `/ready`                                                                     |
| **7**  | Six endpoints through the ALB     | [`07-endpoints-via-alb.txt`](evidence/07-endpoints-via-alb.txt)         | All HTTP 200. `/v1/info` alternates between the two tasks                                                                                     |
| **8**  | CloudWatch JSON request logs      | [`08-cloudwatch-logs.txt`](evidence/08-cloudwatch-logs.txt)             | `{"event": "http_request", ...}` from both task log streams                                                                                   |
| **9**  | Console screenshots               | `evidence/screenshots/01`–`07`                                          | Shown below                                                                                                                                   |
| **10** | Cleanup                           | [`10-cleanup.txt`](evidence/10-cleanup.txt)                             | Exit 0, 00:55–01:04 UTC. No stack, ECR repository, ECS cluster, lab VPC, NAT gateway, Elastic IP, ALB, or log group remained                  |

### **Screenshots**

#### **01: CloudFormation `CREATE_COMPLETE`**

![CloudFormation stack seir-lab02-cobol in CREATE_COMPLETE](evidence/screenshots/01-cloudformation-create-complete.jpg)

#### **02: CloudFormation outputs**

![CloudFormation outputs tab with the ALB URL and resource identifiers](evidence/screenshots/02-cloudformation-outputs.jpg)

#### **03: ECS service with 2 running tasks and 2 healthy targets**

![ECS service showing 2 running, 0 pending, and 2 healthy targets](evidence/screenshots/03-ecs-service-2-running-2-healthy.jpg)

#### **04: ECS service tasks**

![Both ECS service tasks in RUNNING state](evidence/screenshots/04-ecs-service-tasks.jpg)

#### **05: Target group with 2 healthy targets**

![Target group with two healthy IP targets in us-east-1a and us-east-1b](evidence/screenshots/05-target-group-2-healthy.jpg)

#### **06: ECR image digest**

![ECR repository image with digest sha256:800cd982](evidence/screenshots/06-ecr-image-digest.jpg)

#### **07: CloudWatch JSON request logs**

![CloudWatch log events with JSON http_request lines](evidence/screenshots/07-cloudwatch-json-request-logs.jpg)

---

## **Teardown**

Teardown ran on 2026-12-07 from 00:55 to 01:04 UTC and exited 0.

1. **Delete the stack and the dedicated ECR repository.** This deletes every image in the repository named by `ECR_REPO`.

   ```bash
   ACK_DELETE=yes bash scripts/cleanup.sh 2>&1 | tee evidence/10-cleanup.txt
   ```

2. **Confirm nothing billable is left.** Runbook Step 6 has the post-cleanup check, which appends its result to `10-cleanup.txt`. The check found no stack, ECR repository, ECS cluster, lab VPC, NAT gateway, Elastic IP, ALB, or log group. Check the console as well.

3. **Redact the evidence after cleanup,** because `10-cleanup.txt` also contains the account ID.

---

## **Lessons Learned**

**a. Relevance to the customer.**

- **Private by default.** Customers reach the service only through the ALB. The tasks have no public IPs, and their security group accepts port 8080 only from the ALB.
- **Health checks protect users.** Because the ALB checks `/ready`, a task that cannot run COBOL is taken out of rotation before customers see errors.
- **Deploy what you tested.** Pinning the task definition to the image digest means the running tasks are exactly the image that passed local validation.
- **Two AZs.** The two tasks landed in us-east-1a and us-east-1b, so one zone failing does not take the whole service down.

**b. Struggles.**

- **ECR evidence query.** Listing every image in the repository failed with `invalid type for value: None`, because a `docker buildx` push also stores untagged attestation manifests. Querying by tag with `--image-ids imageTag=...` fixed it.
- **Empty CloudWatch evidence.** `/v1/` log lines exist only after the endpoint calls, and CloudWatch can take up to a minute to show them, so the log capture had to run after the curls.
- **Redaction.** The account ID, IAM user, and public IP appear in text output and in every console header and ARN. All of it had to be redacted after cleanup.

**c. Teardown and savings.** The NAT gateway, ALB, Elastic IP, and two Fargate tasks bill by the hour even when idle. The stack ran for about 24 minutes, from deploy at 00:40 UTC to the end of cleanup at 01:04 UTC. Deploying, collecting evidence, and cleaning up in one sitting kept the cost to a fraction of a dollar. The cleanup check confirmed nothing billable remained. The only challenge was making sure the ECR repository was dedicated to this lab, because cleanup deletes every image in it.

---

## **References**

### **AWS documentation**

- [**Amazon ECS task networking options for Fargate**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html): each task gets its own ENI and private IP, which is why the target group uses `TargetType: ip`.
- [**AWS::ECS::Service**](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-ecs-service.html): CloudFormation reference for the service in `infra/lab02.yaml`.
- [**AWS::ElasticLoadBalancingV2::TargetGroup**](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-elasticloadbalancingv2-targetgroup.html): the `ip` target group and its `/ready` health check.
- [**Connect Amazon ECS applications to the internet**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/networking-outbound.html): private subnet and NAT gateway egress for ECR pulls and logs.
- [**Amazon ECR image tag immutability**](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-tag-mutability.html)

### **GitHub repositories**

- [**BalericaAI/SEIR-Foundations `module3/lesson2_cobol/gate02`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/lesson2_cobol/gate02): course starter package.

---

## **Troubleshooting**

### **a. Programs that failed during the lab**

| **Symptom**                                                  | Cause and fix                                                                                                      |
| ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------ |
| **ECR query fails with `invalid type for value: None`**      | Listing every image includes untagged attestation manifests. Query by tag with `--image-ids imageTag=...`          |
| **`08-cloudwatch-logs.txt` is empty**                        | `/v1/` lines exist only after the endpoint calls, and CloudWatch can lag up to a minute. Run the log capture again |
| **`STOP: ...` from `deploy.sh`**                             | A required export from Step 2 is missing in this terminal                                                          |
| **`ALLOWED_CIDR must be a valid global public IPv4 /32...`** | Use `curl -s https://checkip.amazonaws.com` and append `/32`. A LAN address such as `192.168.x.x` is not valid     |
| **`verify.sh` seems frozen**                                 | `aws ecs wait services-stable` polls for up to about 10 minutes. Watch the ECS console meanwhile                   |
| **Console page sends you to a sign-in page**                 | Sign in to the console in the deploy region first. Screenshots must come from the same account as the CLI evidence |

### **b. Misconfiguration and version differences**

| **Symptom**                                   | Check                                                                                                                                                          |
| --------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`CannotPullContainerError`**                | ECR URI, digest, region, execution IAM role, and the private route to the NAT gateway                                                                          |
| **ECS tasks stay `PENDING`**                  | ECS service events, account quotas, the task definition, and ENI networking                                                                                    |
| **Targets stuck `initial`, then `unhealthy`** | Allow the 60-second grace period and two health checks. `/health=200` with `/ready=503` means the COBOL binary in the image is broken, so rebuild and redeploy |
| **ALB URL times out**                         | Your public IP changed, for example after a VPN or Wi-Fi change. Redeploy with the new `ALLOWED_CIDR`. Do not open `0.0.0.0/0`                                 |
| **ECS desired 2 but healthy 1**               | Task startup and ALB health checks. Do not move on until both are healthy                                                                                      |
| **CloudFormation `ROLLBACK_COMPLETE`**        | Open the stack's Events tab, find the first `CREATE_FAILED`, fix that cause, delete the stack, and redeploy                                                    |
| **`AccessDenied` on `iam:PassRole`**          | The lab role lacks permission. Use an instructor-approved least-privilege role. Do not attach admin policies                                                   |
| **Charges after cleanup**                     | Confirm the NAT gateway, ALB, EIP, Fargate tasks, ECR repository, and log group are all gone                                                                   |

### **c. Commands used to troubleshoot**

| **Purpose**                          | Command                                                                                                   |
| ------------------------------------ | --------------------------------------------------------------------------------------------------------- |
| **Which account and user is active** | `aws sts get-caller-identity`                                                                             |
| **Your public IPv4**                 | `curl -s https://checkip.amazonaws.com`                                                                   |
| **Stack status and first failure**   | `aws cloudformation describe-stack-events --stack-name "$STACK_NAME" --region "$AWS_REGION"`              |
| **Service counts and events**        | `aws ecs describe-services --cluster <cluster> --services <service> --region "$AWS_REGION"`               |
| **Target health**                    | `aws elbv2 describe-target-health --target-group-arn <arn> --region "$AWS_REGION"`                        |
| **Image digest by tag**              | `aws ecr describe-images --repository-name "$ECR_REPO" --image-ids imageTag=<tag> --region "$AWS_REGION"` |
| **Recent application logs**          | `aws logs tail <log-group> --since 30m --region "$AWS_REGION"`                                            |

---

## **Author and Contributors**

| **Role**           | **Name**                                 |
| ------------------ | ---------------------------------------- |
| **Author**         | T.I.Q.S.                                 |
| **Group Leader**   | John Sweeney                             |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack |
| **Cloud Platform** | AWS                                      |
| **Lab**            | Module 3 / Lab 02 / Gate 02              |
| **Project**        | COBOL + FastAPI on ECS Fargate           |
| **Version**        | 1.0                                      |
| **Last Updated**   | December 20, 2026                        |

**Contributors:**

- **T.I.Q.S.:** deployment, verification, evidence collection and redaction, cleanup, and this record.
- **SEIR Foundations instructors:** lab design, starter package, and acceptance criteria.
