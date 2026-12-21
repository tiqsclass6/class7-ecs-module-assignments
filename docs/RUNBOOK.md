# **Lab 03 Gate 02 Runbook — Private RDS PostgreSQL + ECS Fargate (Windows / Git Bash)**

**Lab:** SEIR Foundations — Module 3, Lab 03, Gate 02
**Goal:** Move the Gate 01 synthetic ledger into AWS. Run the COBOL/FastAPI API on two private Fargate tasks behind an allowlisted ALB, store the ledger in a private, encrypted RDS PostgreSQL instance, and prove the data survives ECS task replacement.
**AWS needed:** Yes. RDS, NAT gateway, ALB and Fargate bill hourly — about **$0.15/hour**. A full run, including the 8–15 minute deploy and 10 minute cleanup, took about 30 minutes and cost about $0.10.
**Verified:** the full lab was run end to end on 2026-12-07 in Git Bash on Windows 11 with Docker Desktop, and the example output and screenshots below are from that run (redacted). The scripts (`deploy.sh`, `migrate.sh`, `collect_evidence.sh`, `verify_aws.sh`, `cleanup_aws.sh`) were run exactly as shown; the inline `aws`/`curl` snippets in Steps 3, 6, 7 and 9 perform the same queries as that run, split into copy-paste steps.

> **Data warning:** RDS here has no backups and no final snapshot. Cleanup **permanently deletes** the database and every synthetic balance and transfer. Export your evidence before Step 9.

---

## **What you are building**

```text
Your public IP /32 ──► ALB :80 (2 public subnets) ──► ECS service, 2 Fargate tasks :8080 (private subnets, no public IP)
                                                          │
                                                          └──► RDS PostgreSQL 16 :5432 (private, encrypted)
Secrets Manager ──(execution role injects DB_PASSWORD)──► tasks
One-off migration task ──► CREATE TABLE + seed accounts 1001 ($1,000.00) and 1002 ($500.00)
```

Security groups chain: **your /32 → ALB SG (80) → task SG (8080) → DB SG (5432)**. Nothing else can reach the database.

---

## **Prerequisites — check these FIRST**

| **Need**                                         | Check                                                                   |
| ------------------------------------------------ | ----------------------------------------------------------------------- |
| **Gate 01 completed**                            | `seir_lab03_gate01` deliverables done                                   |
| **Docker Desktop running**                       | `docker info --format '{{.OSType}}/{{.Architecture}}'` → `linux/x86_64` |
| **AWS CLI v2 signed in to your sandbox account** | `aws sts get-caller-identity`                                           |
| **Python 3 in Git Bash**                         | `python3 --version`                                                     |
| **No leftover Gate 02 stack or ECR repo**        | see Step 0                                                              |

The scripts refuse to run if the stack or ECR repository already exists, so a leftover from an earlier attempt must be cleaned up first (Step 9).

---

## **Step 0 — Open Git Bash in the gate folder and set variables**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab03_gate02
mkdir -p evidence
export AWS_REGION=us-east-1
export STACK_NAME=seir-m3-lab03-gate02
export ECR_REPO=seir-m3-lab03-gate02
export ALLOWED_CIDR="$(curl -fsS https://checkip.amazonaws.com)/32"
echo "$ALLOWED_CIDR"
aws sts get-caller-identity
```

Check for leftovers. Both commands must return a "does not exist" error:

```bash
aws cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$AWS_REGION" --query 'Stacks[0].StackStatus'
aws ecr describe-repositories --repository-names "$ECR_REPO" --region "$AWS_REGION"
```

Save the identity for deliverable 1 (you will redact it in Step 10):

```bash
{ aws sts get-caller-identity; echo "AWS_REGION=$AWS_REGION"; echo "ALLOWED_CIDR=$ALLOWED_CIDR"; } > evidence/00-identity-and-prechecks.txt
```

**Never** use `0.0.0.0/0`. If your VPN or network changes, your public IP changes and the ALB stops answering you (see Troubleshooting).

---

## **Step 1 — Local checks (free)**

Run the unit tests in a container, so you don't need FastAPI and psycopg installed in Windows Python:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/src" -w /src -e PYTHONDONTWRITEBYTECODE=1 python:3.12-slim-bookworm \
  sh -c "pip install -q --no-cache-dir --root-user-action=ignore -r requirements-dev.txt && python -m unittest discover -s tests -v" 2>&1 | tail -4
```

**Success check:** `Ran 15 tests` and `OK`.

Validate the template, then confirm RDS still offers the pinned PostgreSQL version:

```bash
aws cloudformation validate-template --template-body file://infra/gate02.yaml --region "$AWS_REGION" --query Capabilities
grep EngineVersion infra/gate02.yaml
aws rds describe-orderable-db-instance-options --engine postgres --engine-version 16.16 \
  --db-instance-class db.t3.micro --region "$AWS_REGION" --query 'length(OrderableDBInstanceOptions)'
```

**Success check:** `CAPABILITY_IAM`, `EngineVersion: '16.16'`, and a number greater than 0.

> The template originally pinned `16.10`, which RDS retired in us-east-1. Deploying it fails at the `Database` resource and rolls back. It was pinned to `16.13` for the 2026-12-07 run (the evidence and screenshots show 16.13), then moved to `16.16` on 2026-12-20. If `16.16` is ever retired too, find the current default and update the template:
>
> ```bash
> aws rds describe-db-engine-versions --engine postgres --engine-version 16 --default-only --region "$AWS_REGION" --query 'DBEngineVersions[0].EngineVersion'
> ```

---

## **Step 2 — Deploy (billing starts here)**

`deploy.sh` makes you type your account number back, as a guard against deploying to the wrong account:

```bash
export CONFIRM_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
echo "$CONFIRM_ACCOUNT_ID"          # make sure this is your sandbox account
export GATE01_VALIDATED=yes
export ACK_COSTS=yes
bash scripts/deploy.sh 2>&1 | tee evidence/01-deploy.txt
```

It creates the IMMUTABLE ECR repository, builds and pushes the `linux/amd64` image, pins it **by digest**, and creates the CloudFormation stack. The verified run took about 8 minutes. RDS can take up to 15, so a long wait is normal.

**Success check:** the last lines are

```text
Successfully created/updated stack - seir-m3-lab03-gate02

Stack completed. Database schema is NOT initialized yet.
Next: ACK_MIGRATE=yes bash scripts/migrate.sh
```

---

## **Step 3 — Initialize the schema (one-off migration task)**

```bash
out() { aws cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$AWS_REGION" \
          --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text; }
CLUSTER="$(out ClusterName)"
LOG_GROUP="$(aws cloudformation describe-stack-resource --stack-name "$STACK_NAME" --logical-resource-id LogGroup \
             --region "$AWS_REGION" --query StackResourceDetail.PhysicalResourceId --output text)"

ACK_MIGRATE=yes bash scripts/migrate.sh | tee evidence/05-migration-task.txt
TASK_ID="$(sed -n 's|^Migration task: .*/||p' evidence/05-migration-task.txt)"
aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$TASK_ID" --region "$AWS_REGION" \
  --query 'tasks[0].{lastStatus:lastStatus,stopCode:stopCode,exitCode:containers[0].exitCode}' | tee -a evidence/05-migration-task.txt
aws logs get-log-events --log-group-name "$LOG_GROUP" --log-stream-name "api/api/$TASK_ID" --region "$AWS_REGION" \
  --query 'events[].message' --output text | tee -a evidence/05-migration-task.txt
```

**Success check:** `Migration exit 0`, then `"lastStatus": "STOPPED"`, `"stopCode": "EssentialContainerExited"`, `"exitCode": 0`, and the log line `SCHEMA_MIGRATION_OK`.

Running the migration again does **not** reset balances; the schema is idempotent.

---

## **Step 4 — Collect infrastructure evidence (deliverables 2–4)**

```bash
bash scripts/collect_evidence.sh
```

This read-only helper writes three files. It never reads the secret value.

| **File**                                             | Proves                                                                                                                                      |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| **`evidence/02-ecr-digest-and-stack-resources.txt`** | ECR `IMMUTABLE` and scan-on-push, the image digest, the task definition's `…@sha256:` image, all stack resources `CREATE_COMPLETE`          |
| **`evidence/03-rds-private-encrypted.txt`**          | `PubliclyAccessible False`, `StorageEncrypted True`, `16.13`, both DB subnets route `0.0.0.0/0` to a NAT gateway (`nat-…`)                  |
| **`evidence/04-security-groups.txt`**                | every rule in the lab VPC, ending in `CHECK: RDS SG has exactly one ingress rule, TCP 5432 from the ECS task SG only, no CIDR ranges: PASS` |

**Success check:** the script prints `CHECK: ... PASS`.

---

## **Step 5 — Verify ECS, ALB, RDS and the ledger API**

```bash
bash scripts/verify_aws.sh 2>&1 | tee evidence/06-verify-aws.txt
```

**Success check (from the verified run):**

```text
--- ECS service counts ---        2 / 2 / 0   (desired / running / pending)
--- Target group health ---       10.83.x.x healthy   (two rows)
PASS: COBOL interest, Postgres readiness, persisted transfer, replay idempotency and balance conservation
Transfer ID: <uuid> Balances: 998.75 501.25
PASS: ECS two tasks, ALB targets, private RDS and DB-backed API
```

Each run posts another $1.25, so balances keep moving. That is expected, and it also shows the data persists.

---

## **Step 6 — Transfer, replay and rejection through the ALB (deliverable 7)**

```bash
E="$(out Endpoint)"; J='Content-Type: application/json'
bal() { curl -fsS "$E/v1/accounts/1001"; echo; curl -fsS "$E/v1/accounts/1002"; echo; }
TID="$(python3 -c 'import uuid; print(uuid.uuid4())')"
BODY="{\"transfer_id\":\"$TID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"25.00\"}"
{
  echo "Before:"; bal
  echo "Transfer:";       curl -sS -w "  [HTTP %{http_code}]\n" "$E/v1/transfers" -H "$J" -d "$BODY"
  echo "Replay:";         curl -sS -w "  [HTTP %{http_code}]\n" "$E/v1/transfers" -H "$J" -d "$BODY"
  echo "Changed amount:"; curl -sS -w "  [HTTP %{http_code}]\n" "$E/v1/transfers" -H "$J" -d "${BODY/25.00/30.00}"
  echo "Overdraft:";      curl -sS -w "  [HTTP %{http_code}]\n" "$E/v1/transfers" -H "$J" \
    -d "{\"transfer_id\":\"$(python3 -c 'import uuid; print(uuid.uuid4())')\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"5000.00\"}"
  echo "After:"; bal
} 2>&1 | tee evidence/07-transfer-and-persistence.txt
```

**Success check:**

| **Request**            | Expected                                                                                                |
| ---------------------- | ------------------------------------------------------------------------------------------------------- |
| **Transfer**           | `"replayed":false` `[HTTP 200]`                                                                         |
| **Replay (same body)** | `"replayed":true` `[HTTP 200]`                                                                          |
| **Same ID, 30.00**     | `idempotency key reused for different transfer` `[HTTP 409]`                                            |
| **Overdraft 5000.00**  | `insufficient funds` `[HTTP 409]`                                                                       |
| **Balances**           | moved by exactly 25.00 once (verified run: 998.75 / 501.25 → 973.75 / 526.25); the sum is still 1500.00 |

---

## **Step 7 — Persistence across ECS task replacement (deliverable 7)**

Get instructor approval first: this briefly drops the service to one task.

```bash
S="$(out ServiceName)"; TG="$(out TargetGroupArn)"
tasks() { aws ecs list-tasks --cluster "$CLUSTER" --service-name "$S" --desired-status RUNNING \
            --region "$AWS_REGION" --query taskArns --output text | tr '\t' '\n' | sed 's|.*/||'; }
{
  echo "Balances before:"; bal
  echo "RDS instance: $(out DatabaseId)"
  echo "Tasks before:"; tasks
  STOP="$(tasks | head -1)"; echo "Stopping: $STOP"
  aws ecs stop-task --cluster "$CLUSTER" --task "$STOP" --reason "Lab03 Gate02 persistence exercise" \
    --region "$AWS_REGION" --query task.lastStatus --output text
} 2>&1 | tee -a evidence/07-transfer-and-persistence.txt
```

Watch the service recover. Run this every 15 seconds or so until it shows `2 2 0` and `2`:

```bash
aws ecs describe-services --cluster "$CLUSTER" --services "$S" --region "$AWS_REGION" \
  --query 'services[0].[desiredCount,runningCount,pendingCount]' --output text
aws elbv2 describe-target-health --target-group-arn "$TG" --region "$AWS_REGION" \
  --query 'length(TargetHealthDescriptions[?TargetHealth.State==`healthy`])'
```

In the verified run it went `2/1/0 → 2/1/1 → 2/2/0` with 2 healthy targets after about 90 seconds. Then record the result:

```bash
{ echo "Tasks after:"; tasks; echo "Balances after:"; bal; } 2>&1 | tee -a evidence/07-transfer-and-persistence.txt
```

**Success check:** one task ID is new, one is unchanged, and the balances match "before" exactly (verified run: 973.75 / 526.25 both times). **Do not** delete or replace the RDS instance; that is not part of this exercise.

Why it works: the task holds no ledger state. Balances live on the RDS instance's storage, so a replacement task connects to the same endpoint and reads the same rows.

---

## **Step 8 — Console screenshots**

Take these **before** cleanup, with the console at full size. Save them in `docs/images/`. Never click **Retrieve secret value** in Secrets Manager.

**ECR → Repositories → `seir-m3-lab03-gate02`** — the tagged image and its `sha256` digest:

![ECR image list with tag and digest](images/01-ecr-immutable-image-digest.png)

**CloudFormation → stack → Resources** — 34 resources `CREATE_COMPLETE`:

![CloudFormation Resources tab](images/02-cloudformation-stack-resources.png)

**RDS → database → Connectivity & security** — Available, *Internet access gateway: Disabled* (the console's wording for not publicly accessible):

![RDS connectivity, internet access gateway disabled](images/03a-rds-connectivity-no-internet-access.png)

**RDS → database → Configuration** — engine 16.13, *Encryption: Enabled*:

![RDS configuration, encryption enabled](images/03b-rds-configuration-encrypted.png)

**RDS → Connectivity & security → Security group rules** — the only inbound rule is the task security group:

![RDS security group rules](images/04-rds-security-group-rules.png)

**ECS → cluster → Tasks → migration task → Container details** — Stopped, *Exit code: 0*:

![Migration task stopped, exit code 0](images/05a-migration-task-stopped-exit-0.png)

**CloudWatch → log group → `api/api/<migration task id>`** — `SCHEMA_MIGRATION_OK`:

![Migration log line](images/05b-migration-log-schema-migration-ok.png)

**ECS → service → Tasks** — 2 running (taken right after Step 7, so the stopped task shows *Deactivating*):

![ECS service tasks](images/06a-ecs-service-tasks.png)

**EC2 → Target groups → targets** — 2 healthy (the replaced task's target shows *Draining* for up to 300 seconds):

![Target group targets](images/06b-target-group-healthy-targets.png)

**Secrets Manager → secret** — metadata only:

![Secrets Manager metadata](images/07-secrets-manager-metadata-only.png)

---

## **Step 9 — Cleanup (permanent)**

Only after Steps 1–8 are saved and your instructor confirms nothing else is needed:

```bash
export ACK_PERMANENT_DELETE=yes
bash scripts/cleanup_aws.sh 2>&1 | tee evidence/09-cleanup.txt
```

It deletes the stack (RDS, NAT, ALB, ECS, VPC, secret) and then the tagged ECR repository. The verified run took about 10 minutes. **Success check:** `Cleanup complete.`

Confirm nothing billable is left. Every line should be empty or a "does not exist" error:

```bash
{
aws cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$AWS_REGION" 2>&1 | tail -1
aws ecr describe-repositories --repository-names "$ECR_REPO" --region "$AWS_REGION" 2>&1 | tail -1
aws rds describe-db-instances --region "$AWS_REGION" --query "DBInstances[?starts_with(DBInstanceIdentifier,'seir-m3-lab03')].DBInstanceIdentifier" --output text
aws ec2 describe-nat-gateways --region "$AWS_REGION" --filter Name=state,Values=pending,available --query 'NatGateways[].NatGatewayId' --output text
aws ec2 describe-addresses --region "$AWS_REGION" --query 'Addresses[].AllocationId' --output text
aws elbv2 describe-load-balancers --region "$AWS_REGION" --query 'LoadBalancers[].LoadBalancerName' --output text
aws ec2 describe-vpcs --region "$AWS_REGION" --filters Name=cidr,Values=10.83.0.0/16 --query 'Vpcs[].VpcId' --output text
} 2>&1 | tee -a evidence/09-cleanup.txt
```

Cleanup screenshots (deliverable 8):

**CloudFormation → Stacks**, filter status *Deleted*, search `seir-m3-lab03`:

![Stack DELETE_COMPLETE](images/08a-cleanup-stack-delete-complete.png)

**RDS → Databases**:

![No RDS databases](images/08b-cleanup-rds-no-databases.png)

**ECR → Private repositories**, filter `seir-m3-lab03` (filter first, so other repositories' URIs, which contain your account ID, are not captured):

![ECR repository deleted](images/08c-cleanup-ecr-repo-deleted.png)

---

## **Step 10 — Redact before submitting**

**Text evidence** — replace your account ID, IAM user ID and name, and public IP:

```bash
ACCT=$(aws sts get-caller-identity --query Account --output text)
UID_=$(aws sts get-caller-identity --query UserId --output text)
UNAME=$(aws sts get-caller-identity --query Arn --output text | sed 's|.*/||')
MYIP_RE=$(printf '%s' "${ALLOWED_CIDR%/32}" | sed 's/\./\\./g')
sed -i -e "s/$ACCT/[REDACTED_ACCOUNT_ID]/g" -e "s/$UID_/[REDACTED_USER_ID]/g" \
       -e "s|user/$UNAME|user/[REDACTED_IAM_USER]|g" -e "s/$MYIP_RE/[REDACTED_PUBLIC_IP]/g" evidence/*.txt
grep -rnF -e "$ACCT" -e "$UID_" -e "${ALLOWED_CIDR%/32}" evidence/ || echo 'CLEAN'
```

**Screenshots** — black out:

- the console header, top right: your account name and account ID;
- any ARN that contains your account ID (CloudFormation *Physical ID* column, Secrets Manager *Secret ARN*, target group *Details*);
- the ECR URI of any repository other than this lab's.

The `sha256` digest, security group IDs, subnet IDs and the RDS identifier are not account secrets.

---

## **Deliverables**

| **#** | Deliverable                                                                     | Evidence                                     | Screenshots   |
| ----- | ------------------------------------------------------------------------------- | -------------------------------------------- | ------------- |
| **1** | AWS identity/account and region (redacted)                                      | `evidence/00-identity-and-prechecks.txt`     | —             |
| **2** | ECR immutable image digest and successful stack resource list                   | `evidence/01-deploy.txt`, `evidence/02-…txt` | 01, 02        |
| **3** | RDS metadata proving private access and encryption                              | `evidence/03-…txt`                           | 03a, 03b, 07  |
| **4** | DB accepts only the ECS task SG on 5432                                         | `evidence/04-…txt`                           | 04            |
| **5** | Migration task STOPPED, `exitCode=0`, `SCHEMA_MIGRATION_OK`                     | `evidence/05-…txt`                           | 05a, 05b      |
| **6** | ECS desired/running = 2, two healthy ALB IP targets                             | `evidence/06-…txt`                           | 06a, 06b      |
| **7** | Transfer, idempotent replay, balance conservation, task-replacement persistence | `evidence/06-…txt`, `evidence/07-…txt`       | 06a, 06b      |
| **8** | Cleanup screenshot or instructor-approved exception                             | `evidence/09-cleanup.txt`                    | 08a, 08b, 08c |

A completed, redacted example with every file is in [`../evidence/EVIDENCE.md`](../evidence/EVIDENCE.md).

---

## **Troubleshooting**

| **Symptom**                                                            | Cause and fix                                                                                                                                                                                               |
| ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Stack rolls back at `Database` with "Cannot find version 16.x"**     | The pinned PostgreSQL minor version was retired. Delete the `ROLLBACK_COMPLETE` stack and the ECR repo (`ACK_PERMANENT_DELETE=yes bash scripts/cleanup_aws.sh`), update `EngineVersion` (Step 1), redeploy. |
| **`Stack already exists` / `Dedicated ECR repository already exists`** | Leftover from an earlier attempt. Inspect it, then run cleanup before redeploying.                                                                                                                          |
| **`ALLOWED_CIDR must be the actual public IPv4/32`**                   | Re-run the `export ALLOWED_CIDR=...` line from Step 0.                                                                                                                                                      |
| **`curl` to the ALB times out**                                        | Your public IP changed (VPN, Wi-Fi). Compare `curl -fsS https://checkip.amazonaws.com` with the ALB security group rule; the stack is create-only, so clean up and redeploy with the new IP.                |
| **`CannotPullContainerError`**                                         | ECR permissions, NAT route or the image digest. Check the task's stopped reason.                                                                                                                            |
| **`ResourceInitializationError`**                                      | Secrets Manager permission or NAT path. Check the execution role and the private route table.                                                                                                               |
| **`/ready` 200 but `/db/ready` 503**                                   | COBOL is fine, RDS is not reachable: check RDS status, the DB SG rule and the app logs. The ALB health check deliberately uses `/ready` only.                                                               |
| **`404 account not found`**                                            | The migration has not run or failed. Repeat Step 3.                                                                                                                                                         |
| **AWS CLI `ParamValidation` / `Bad value for --query`**                | A JMESPath typo; copy the command exactly. Git Bash keeps the single-quoted backticks intact.                                                                                                               |
| **Unit tests fail with `ModuleNotFoundError`**                         | You ran them with Windows Python. Use the Docker command in Step 1.                                                                                                                                         |
