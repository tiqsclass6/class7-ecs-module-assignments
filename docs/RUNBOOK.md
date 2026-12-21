# **Gate 02 Runbook — Deploy the COBOL + FastAPI service to AWS ECS Fargate**

**Lab:** SEIR Foundations — Module 3, Lab 02, Gate 02
**Audience:** Students who completed Gate 01 (this runbook is self-contained — you do not need to have read any other document first, but you DO need a passing Gate 01)
**Goal:** Push the Gate 01 image to Amazon ECR and run it as a two-task **ECS Fargate service** in private subnets behind an internet-facing **Application Load Balancer**, reachable only from your own IP.

> **COSTS — READ THIS FIRST.** This gate creates a **NAT gateway, an ALB, an Elastic IP, two Fargate tasks, an ECR repository, and CloudWatch logs**. The NAT gateway and ALB bill **per hour even when idle**. Deploy, collect your evidence, and run the cleanup the same day. Never leave this running overnight. Use a disposable lab/sandbox AWS account, not anything shared or production.
> **Security guardrails.** The ALB speaks plain HTTP (no TLS) and is restricted to your single public IPv4 (`/32`). **Never widen the allowlist to `0.0.0.0/0`** — both the deploy script and the CloudFormation template reject it. Synthetic data only.

**Verification status:** every command below was executed and its output captured. Steps marked **[LIVE AWS — verified]** were run end to end against a real lab account in `us-east-1` on 2026-12-06: deploy, verify, evidence collection, cleanup and redaction. Their expected output comes from that run.

**Evidence:** you finish this lab by handing in an `evidence/` folder. Steps 1, 3 and 6 save their output straight into it, Step 5 collects the rest, and Step 7 redacts it. [`evidence/EVIDENCE.md`](../evidence/EVIDENCE.md) is a completed, redacted example. Make `evidence/` before you start:

```bash
mkdir -p evidence/screenshots
```

---

## **What you are building**

```text
Your workstation (your public /32 only)
        │  HTTP :80 (no TLS — lab only)
Internet-facing ALB (2 public subnets)
        │  target group: /ready must return 200
Fargate task A (private subnet, AZ1)   Fargate task B (private subnet, AZ2)
   FastAPI :8080 → GnuCOBOL               FastAPI :8080 → GnuCOBOL
        └────────── CloudWatch Logs ──────────┘
ECR image pulls + log writes go out through ONE shared NAT gateway
```

---

## **Prerequisites — check these FIRST**

- [ ] **Gate 01 actually passed on your machine**: local build, the six endpoints, direct COBOL execution, and the broken-binary `/ready=503` experiment. Do not fake this — Step 2 makes you attest to it.
- [ ] **AWS CLI v2** authenticated: `aws sts get-caller-identity` returns your lab account (not a personal/production one).
- [ ] **IAM permissions** for CloudFormation, EC2/VPC (incl. NAT + EIP), ECR, ECS, `iam:CreateRole`/`iam:PassRole`, ELB, CloudWatch Logs.
- [ ] **Docker** running (`docker version` shows a Server), **python3**, **curl**, **bash**.
- [ ] Your **public IPv4**: `curl -s https://checkip.amazonaws.com` — note it; you need it as `<YOUR_IP>/32`. (A private address like `10.x.x.x` or `192.168.x.x` is your LAN IP, not this.)
- [ ] Instructor/budget approval for roughly a few USD of hourly charges while deployed.

---

## **Step 1 — Re-validate locally (same machine you will deploy from)**

```bash
cd module3/lesson2_cobol/gate02   # from the root of your SEIR-Foundations clone
python3 -m pip install -r requirements-dev.txt
python3 -m pytest tests/ -v 2>&1 | tee evidence/00-local-tests-and-smoke.txt
```

Expected: the same 9 tests as Gate 01, ending in:

```text
========================= 9 passed, 1 warning in 0.29s =========================
```

Then build and smoke-test the Gate 02 image locally (it is the same application):

```bash
docker build --platform linux/amd64 -t seir-cobol-lab02:gate02-local .
docker run --rm --platform linux/amd64 --name seir-lab02-g2 -p 127.0.0.1:8080:8080 seir-cobol-lab02:gate02-local
# Second terminal:
BASE=http://127.0.0.1:8080 bash scripts/smoke.sh | tee -a evidence/00-local-tests-and-smoke.txt
```

Expected smoke output (exact; `hostname` and the `version` field — `gate02` here — vary):

```text
Checking /health and /ready
{"status":"healthy"}
{"status":"ready"}
{"hostname":"<container-id>","version":"gate02"}
{"interest":"100.00","total":"1100.00","currency":"USD","method":"simple"}
{"monthly_payment":"100.00","currency":"USD"}
{"decision":"APPROVED","posted":false}
```

Stop the local container (`Ctrl-C`). **Success check:** 9 tests passed and the six smoke lines match.

---

## **Step 2 — Set context and explicit acknowledgements**

```bash
export AWS_REGION=us-east-1            # use your assigned classroom region
export STACK_NAME=seir-lab02-cobol
export ECR_REPO=seir-lab02-cobol       # cleanup will DELETE this whole repository — keep it lab-only
export ALLOWED_CIDR='<YOUR_IP>/32'     # from the prerequisites, e.g. 198.51.100.7 → your real one
export GATE01_VALIDATED=yes            # ONLY if Step 1 and Gate 01 truly passed
export ACK_COSTS=yes                   # ONLY after reading the cost warning above
aws sts get-caller-identity
```

The deploy script refuses to run otherwise. The refusal messages (captured verbatim):

```text
STOP: Validate Gate 01 local integration, then set GATE01_VALIDATED=yes
STOP: NAT Gateway, ALB, Fargate, EIP and logs incur charges. Set ACK_COSTS=yes only after review.
```

And if `ALLOWED_CIDR` is private, not `/32`, or a reserved/documentation address, it exits with:

```text
ALLOWED_CIDR must be a valid global public IPv4 /32, e.g. 203.0.113.1/32 is documentation-only and NOT valid
```

**Success check:** `aws sts get-caller-identity` shows your lab account, and all five variables are exported in THIS terminal (exports do not survive new terminals).

---

## **Step 3 — Deploy  [LIVE AWS — verified]**

```bash
aws sts get-caller-identity --output json | tee evidence/01-sts-identity.txt
bash scripts/deploy.sh 2>&1 | tee evidence/03-deploy-output.log
```

What it does, in order: verifies identity and acknowledgements → creates the immutable-tag ECR repository if missing → builds and pushes a `linux/amd64` image under a unique timestamp tag → resolves the image **digest** → deploys `infra/lab02.yaml` with `ImageUri=<repo>@sha256:...`. Expected final lines:

```text
Deployment requested. Do not assume stack success implies healthy containers.
NEXT: bash scripts/verify.sh
CLEANUP: ACK_DELETE=yes bash scripts/cleanup.sh
ECR REPOSITORY: seir-lab02-cobol (cleanup deletes the entire repository)
```

Expect the CloudFormation deploy to take **5–10 minutes** (the NAT gateway is the slow part). **Success check:** the script prints the stack outputs table (including `AlbUrl`) with no error. The `sha256:` digest is on the `Deploying image:` line of `evidence/03-deploy-output.log`.

---

## **Step 4 — Verify the deployment  [LIVE AWS — verified]**

```bash
bash scripts/verify.sh
```

The script waits for service stability (the `aws ecs wait services-stable` step can sit silently for **up to ~10 minutes** — it is not hung), then checks. The pass line (exact string from the script):

```text
PASS: desired=2, running=2, 2 healthy IP targets
```

followed by the same six smoke-test lines as Step 1 (now served through the ALB) and a table of the two running tasks with their private subnets. **Success check:** the `PASS` line, two `healthy` targets in the table, and the smoke outputs.

Manual spot-check from your allowed IP:

```bash
curl -s "$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query 'Stacks[0].Outputs[?OutputKey==`AlbUrl`].OutputValue | [0]' --output text)/v1/info"
```

Expected: `{"hostname":"ip-10-72-<x>-<y>.ec2.internal","version":"gate02"}`. On Fargate the hostname comes from the task's private IP, not the task ID. Run it a few times: the hostname should alternate between the two tasks, one in `10.72.10.x` (AZ1) and one in `10.72.11.x` (AZ2).

---

## **Step 5 — Collect evidence  [LIVE AWS — verified]**

Do this **while the stack is still running**: after Step 4 passes and before cleanup. Every command is read-only.

### **5a — The evidence checklist**

| **#**  | Evidence                           | File                           | Pass criterion                                                                                                               |
| ------ | ---------------------------------- | ------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| **0**  | Local tests + local smoke (Step 1) | `00-local-tests-and-smoke.txt` | `9 passed`; the six smoke lines match Step 1                                                                                 |
| **1**  | Caller identity (Step 3)           | `01-sts-identity.txt`          | Your **lab** account, not a personal or production one                                                                       |
| **2**  | ECR image digest                   | `02-ecr-image-digest.txt`      | Repo `IMMUTABLE` with scan on push; the task definition image ends in `@sha256:...`, and that digest matches your pushed tag |
| **3**  | Deploy output (Step 3)             | `03-deploy-output.log`         | `Successfully created/updated stack` and the outputs table                                                                   |
| **4**  | CloudFormation stack               | `04-cloudformation.txt`        | `CREATE_COMPLETE`; every resource `CREATE_COMPLETE`                                                                          |
| **5**  | ECS service and task placement     | `05-ecs-service-tasks.txt`     | desired `2`, running `2`, `assignPublicIp: DISABLED`, circuit breaker on; the two tasks are in **different subnets and AZs** |
| **6**  | Target group health                | `06-target-health.txt`         | **Two `healthy`** targets, type `ip`, port `8080`, health path `/ready`                                                      |
| **7**  | Six endpoints through the ALB      | `07-endpoints-via-alb.txt`     | All six return `HTTP 200` with the Step 1 bodies; repeated `/v1/info` calls alternate between both tasks                     |
| **8**  | CloudWatch JSON request logs       | `08-cloudwatch-logs.txt`       | `{"event": "http_request", ...}` lines for `/v1/*` paths from **both** task log streams                                      |
| **9**  | Console screenshots                | `screenshots/01`–`07`          | See 5c                                                                                                                       |
| **10** | Cleanup proof (Step 6)             | `10-cleanup.txt`               | Cleanup exits 0; nothing left from the lab                                                                                   |
| —      | Index and written explanation      | `EVIDENCE.md`                  | See 5d                                                                                                                       |

### **5b — Capture the CLI evidence**

Run these from the gate root in the same terminal as Step 2. They read the resource names from the stack outputs.

```bash
export AWS_DEFAULT_REGION="$AWS_REGION"
out() { aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text; }
CLUSTER=$(out ClusterName); SERVICE=$(out ServiceName); TG=$(out TargetGroupArn)
ALB=$(out AlbUrl); LG=$(out LogGroupName)
TAG=$(grep -o 'gate02-[0-9TZ]*' evidence/03-deploy-output.log | head -1)

# 2 — ECR repo, pushed image, and the digest the task definition actually runs
{ aws ecr describe-repositories --repository-names "$ECR_REPO" \
    --query 'repositories[0].{uri:repositoryUri,tagMutability:imageTagMutability,scanOnPush:imageScanningConfiguration.scanOnPush}' --output table
  aws ecr describe-images --repository-name "$ECR_REPO" --image-ids imageTag="$TAG" \
    --query 'imageDetails[*].{digest:imageDigest,tag:imageTags[0],pushedAt:imagePushedAt}' --output table
  echo 'Task definition image:'
  aws ecs describe-task-definition --task-definition seir-m3-lab02 \
    --query 'taskDefinition.containerDefinitions[0].image' --output text
} > evidence/02-ecr-image-digest.txt

# 4 — CloudFormation status, outputs, resources
{ aws cloudformation describe-stacks --stack-name "$STACK_NAME" --query 'Stacks[0].{status:StackStatus,created:CreationTime}' --output table
  aws cloudformation describe-stacks --stack-name "$STACK_NAME" --query 'Stacks[0].Outputs[*].{key:OutputKey,value:OutputValue}' --output table
  aws cloudformation describe-stack-resources --stack-name "$STACK_NAME" \
    --query 'StackResources[*].{logical:LogicalResourceId,type:ResourceType,status:ResourceStatus}' --output table
} > evidence/04-cloudformation.txt

# 5 — ECS service and where each task landed
{ aws ecs describe-services --cluster "$CLUSTER" --services "$SERVICE" \
    --query 'services[0].{status:status,desired:desiredCount,running:runningCount,pending:pendingCount,launchType:launchType,circuitBreaker:deploymentConfiguration.deploymentCircuitBreaker,assignPublicIp:networkConfiguration.awsvpcConfiguration.assignPublicIp}' --output json
  read -r -a TASK_ARNS <<< "$(aws ecs list-tasks --cluster "$CLUSTER" --service-name "$SERVICE" --desired-status RUNNING --query taskArns --output text)"
  aws ecs describe-tasks --cluster "$CLUSTER" --tasks "${TASK_ARNS[@]}" \
    --query 'tasks[*].{task:taskArn,status:lastStatus,az:availabilityZone,subnet:attachments[0].details[?name==`subnetId`].value|[0],ip:attachments[0].details[?name==`privateIPv4Address`].value|[0]}' --output table
  aws ecs describe-services --cluster "$CLUSTER" --services "$SERVICE" --query 'services[0].events[0:6].[createdAt,message]' --output text
} > evidence/05-ecs-service-tasks.txt

# 6 — Target health and health-check configuration
{ aws elbv2 describe-target-health --target-group-arn "$TG" \
    --query 'TargetHealthDescriptions[*].{target:Target.Id,port:Target.Port,az:Target.AvailabilityZone,status:TargetHealth.State}' --output table
  aws elbv2 describe-target-groups --target-group-arns "$TG" \
    --query 'TargetGroups[0].{type:TargetType,port:Port,healthPath:HealthCheckPath,matcher:Matcher.HttpCode}' --output table
} > evidence/06-target-health.txt

# 7 — The six endpoints through the ALB, with status codes, then load balancing
{ for p in /health /ready /v1/info; do echo "GET $p"; curl -fsS -w '  [HTTP %{http_code}]\n' "$ALB$p"; done
  echo 'POST /v1/interest';          curl -fsS -w '  [HTTP %{http_code}]\n' -H 'Content-Type: application/json' -d '{"principal":"1000.00","annual_rate_percent":"5.00","years":2}' "$ALB/v1/interest"
  echo 'POST /v1/loan-payment';      curl -fsS -w '  [HTTP %{http_code}]\n' -H 'Content-Type: application/json' -d '{"principal":"1200.00","annual_rate_percent":"0.00","months":12}' "$ALB/v1/loan-payment"
  echo 'POST /v1/transfer/validate'; curl -fsS -w '  [HTTP %{http_code}]\n' -H 'Content-Type: application/json' -d '{"amount":"250.00","available_balance":"500.00"}' "$ALB/v1/transfer/validate"
  echo '/v1/info x6 (load balancing):'; for i in 1 2 3 4 5 6; do curl -s "$ALB/v1/info"; echo; done
} > evidence/07-endpoints-via-alb.txt

# 8 — JSON application request logs (run after #7 so the /v1 requests exist)
{ aws logs filter-log-events --log-group-name "$LG" --filter-pattern '"http_request" "/v1/"' \
    --query 'events[*].[logStreamName,message]' --output text | tail -12
  echo; echo 'ALB health checks hitting /ready:'
  aws logs filter-log-events --log-group-name "$LG" --filter-pattern '"http_request" "/ready"' \
    --max-items 4 --query 'events[*].[logStreamName,message]' --output text | grep -v '^None'
} > evidence/08-cloudwatch-logs.txt

ls -l evidence/
```

Look at each file against the pass criteria in 5a before you move on. If `08` is empty, wait a minute: CloudWatch can take up to a minute to show new log events.

> Use `--image-ids imageTag=...` for the ECR query. Listing every image in the repo fails on `imageTags[0]`/`join()`, because a `docker buildx` push also stores untagged attestation manifests.

### **5c — Console screenshots**

Sign in to the AWS console in the deploy region and save these to `evidence/screenshots/`:

| **File**                                     | Console page                                                     | Must show                                          |
| -------------------------------------------- | ---------------------------------------------------------------- | -------------------------------------------------- |
| **`01-cloudformation-create-complete.jpg`**  | CloudFormation → stack → **Stack info**                          | Status `CREATE_COMPLETE`                           |
| **`02-cloudformation-outputs.jpg`**          | CloudFormation → stack → **Outputs**                             | All 8 outputs, including `AlbUrl`                  |
| **`03-ecs-service-2-running-2-healthy.jpg`** | ECS → cluster → service → **Health and metrics**                 | `2 running / 0 pending`, target health `2 Healthy` |
| **`04-ecs-service-tasks.jpg`**               | ECS → service → **Tasks**                                        | Both tasks `Running`                               |
| **`05-target-group-2-healthy.jpg`**          | EC2 → Target groups → group → **Targets** (scroll down)          | Two targets `Healthy`, one per AZ                  |
| **`06-ecr-image-digest.jpg`**                | ECR → `seir-lab02-cobol` → Images                                | Your `gate02-...` tag and `sha256:` digest         |
| **`07-cloudwatch-json-request-logs.jpg`**    | CloudWatch → Log groups → group → a task stream, filter `"/v1/"` | JSON `http_request` lines                          |

The CloudWatch log viewer can take 10–15 seconds to load. Wait until the rows appear before you take the screenshot.

### **5d — Write `evidence/EVIDENCE.md`**

Make an index that maps each row of 5a to its file and actual result (digest, subnets, AZs, target IPs). Then answer in **5–10 sentences** (the README requirement):

1. How a request gets from your /32 to the ALB, the target group, and a private Fargate task, and why the ALB is internet-facing while tasks have no public IP.
2. Why the target type must be `ip` for Fargate `awsvpc` networking.
3. How private tasks reach ECR and CloudWatch (the NAT gateway), and why that costs money even when idle.
4. The difference between `/health` (FastAPI liveness, no COBOL) and `/ready` (runs the COBOL binary), and why the ALB health check uses `/ready`.
5. What digest pinning, the deployment circuit breaker and desired count `2` give you.

**Success check:** files `00`–`08` and screenshots `01`–`07` exist and each meets its pass criterion.

---

## **Troubleshooting**

| **Symptom**                                                  | Fix                                                                                                                                                                             |
| ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`STOP: ...` from deploy.sh**                               | Reread Step 2 — a required export is missing in this terminal                                                                                                                   |
| **`ALLOWED_CIDR must be a valid global public IPv4 /32...`** | Use `curl -s https://checkip.amazonaws.com`; append `/32`; never a private/VPN-internal address                                                                                 |
| **`CannotPullContainerError` in ECS events**                 | Wrong region, missing NAT route, or execution role problem — check CloudFormation created `PrivateInternetRoute` and the stack is in the SAME region as the ECR repo            |
| **Targets stuck `initial` then `unhealthy`**                 | Give the 60 s grace period + 2 health checks; then check `/ready` via logs: `/health=200` but `/ready=503` means the COBOL binary is broken in the image — rebuild and redeploy |
| **ALB URL times out from your machine**                      | Your public IP changed (VPN, café Wi-Fi). Re-run `curl -s https://checkip.amazonaws.com`; if different, redeploy with the new `ALLOWED_CIDR` — do **not** open `0.0.0.0/0`      |
| **`AccessDenied` on `iam:PassRole`**                         | Your lab role lacks permission; ask the instructor — do not attach admin policies yourself                                                                                      |
| **CloudFormation `ROLLBACK_COMPLETE`**                       | Open the stack's **Events** tab, find the FIRST `CREATE_FAILED`, fix that cause, delete the stack, redeploy                                                                     |
| **`verify.sh` seems frozen**                                 | `aws ecs wait services-stable` polls up to ~10 min; watch the ECS console meanwhile                                                                                             |
| **Charges after cleanup**                                    | See Step 6 below — confirm NAT, ALB, EIP, ECS service, ECR repo, and the log group are all gone in the console                                                                  |
| **`08-cloudwatch-logs.txt` is empty**                        | CloudWatch can take up to a minute to show new events, and `/v1/` lines only exist after you run the `07` curls. Re-run `#8`                                                    |
| **ECR query fails with `invalid type for value: None`**      | You listed every image in the repo, and the untagged attestation manifests break `join()`. Query by tag (`--image-ids imageTag=...`) as Step 5b does                            |
| **Console page sends you to a sign-in page**                 | Sign in to the console in the deploy region first; screenshots must come from the same account as the CLI evidence                                                              |

---

## **Step 6 — Cleanup — MANDATORY, same day  [LIVE AWS — verified]**

Finish Step 5 first: once cleanup runs, the stack and image are gone and the evidence cannot be recollected.

```bash
ACK_DELETE=yes bash scripts/cleanup.sh 2>&1 | tee evidence/10-cleanup.txt
```

The stack deletion takes about **9 minutes** (the NAT gateway is the slow part). The script prints nothing while it waits.

Without the acknowledgement it refuses (captured verbatim):

```text
STOP: cleanup deletes the stack and ENTIRE ECR_REPO. Set ACK_DELETE=yes after confirming names.
```

> **WARNING:** cleanup deletes the CloudFormation stack **and the entire ECR repository named in `ECR_REPO`, including every image in it** — never point `ECR_REPO` at a shared repository.

Then prove that nothing billable is left, and add the proof to the cleanup evidence:

```bash
{ echo '=== Post-cleanup verification ==='
  echo 'Stack:';         aws cloudformation describe-stacks --stack-name "$STACK_NAME" --query 'Stacks[0].StackStatus' --output text 2>&1
  echo 'ECR repo:';      aws ecr describe-repositories --repository-names "$ECR_REPO" 2>&1
  echo 'ECS clusters:';  aws ecs list-clusters --query "clusterArns[?contains(@,'$STACK_NAME')]" --output text
  echo 'Lab VPC:';       aws ec2 describe-vpcs --filters Name=cidr,Values=10.72.0.0/16 --query 'Vpcs[*].VpcId' --output text
  echo 'NAT gateways:';  aws ec2 describe-nat-gateways --filter Name=state,Values=pending,available,deleting --query 'NatGateways[*].NatGatewayId' --output text
  echo 'Elastic IPs:';   aws ec2 describe-addresses --query 'Addresses[*].PublicIp' --output text
  echo 'Load balancers:'; aws elbv2 describe-load-balancers --query "LoadBalancers[?starts_with(LoadBalancerName,'seir-l')].LoadBalancerName" --output text
  echo 'Log groups:';    aws logs describe-log-groups --log-group-name-prefix "$STACK_NAME" --query 'logGroups[*].logGroupName' --output text
} >> evidence/10-cleanup.txt 2>&1
cat evidence/10-cleanup.txt
```

**Success check:** the stack shows `does not exist`, the ECR repo shows `RepositoryNotFoundException`, and every other line is blank. The NAT gateway, Elastic IP and load balancer lines only cover this region and account, so a non-empty line could belong to something else in a shared account. Check it before you assume the lab left it behind. You can also confirm in the console (CloudFormation, ECS, EC2 → NAT gateways / Elastic IPs / Load balancers, ECR).

---

## **Step 7 — Redact and finalize the evidence**

Your evidence contains your **AWS account ID, IAM user ID and name, and your public IP**. The console screenshots also show your **name and account ID** in the top-right header. Redact all of them before you submit. Do this after Step 6, because `10-cleanup.txt` contains the account ID too.

**Text files** (Git Bash or Linux `sed`; on macOS use `sed -i ''`). Run this while your AWS session still works:

```bash
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
USERID=$(aws sts get-caller-identity --query UserId --output text)
IAMUSER=$(aws sts get-caller-identity --query Arn --output text | awk -F/ '{print $NF}')
MYIP_RE=$(printf '%s' "${ALLOWED_CIDR%/32}" | sed 's/\./\\./g')   # your IP, dots escaped for the regex
sed -i -e "s/$ACCOUNT/[REDACTED_ACCOUNT_ID]/g" -e "s/$USERID/[REDACTED_USER_ID]/g" \
       -e "s/$IAMUSER/[REDACTED_IAM_USER]/g" -e "s/$MYIP_RE/[REDACTED_PUBLIC_IP]/g" \
       evidence/*.txt evidence/*.log evidence/*.md
grep -rnE "$ACCOUNT|$USERID|$MYIP_RE" evidence/ || echo 'CLEAN: no account ID, user ID or public IP left'
```

Be careful if your IAM user name is a common word such as `admin`. The `$IAMUSER` substitution replaces it everywhere in the text. Remove that `-e` and redact the name by hand instead.

**Screenshots:** in an image editor, cover these with solid boxes. Blur can sometimes be reversed, so don't use it.

- **All screenshots:** the top-right header (your name and account ID, and the IAM user name under it)
- **Any ARN**, because ARNs contain the account ID: the Stack ID on `01`, `TargetGroupArn` on `02`, and the Service ARN on `03`

Open each image afterwards and check it. Keep the pass evidence readable: `CREATE_COMPLETE`, the running/healthy counts and the digest.

**Delete the unredacted originals**, including any copies your screenshot tool saved elsewhere. The only evidence left should be the redacted files in `evidence/`.

**Success check:** the `grep` prints `CLEAN`, no screenshot shows your name, account ID or an ARN, and `evidence/EVIDENCE.md` lists every item in 5a.

**Next:** Gate 03 (`../gate03/runbook.md`) deliberately breaks this deployment to study ECS recovery — do **not** run Gate 03 experiments as part of Gate 02, and do not clean up yet if you are continuing to Gate 03 today.
