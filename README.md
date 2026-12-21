# **SEIR Foundations — Module 3 / Lab 03 / Gate 02: Private Amazon RDS PostgreSQL + ECS Fargate Ledger**

> Move the Gate 01 synthetic ledger into AWS: a private, encrypted RDS PostgreSQL database behind a two-task ECS Fargate service and an allowlisted ALB, with the database password injected from Secrets Manager and the schema created by a one-off migration task.

**![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Lab%2003%20Gate%2002-1F6FEB?style=for-the-badge)**
**![Amazon RDS](https://img.shields.io/badge/Amazon%20RDS-PostgreSQL%2016.16-527FFF?style=for-the-badge&logo=amazonrds&logoColor=white)**
**![AWS ECS Fargate](https://img.shields.io/badge/AWS-ECS%20Fargate-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![CloudFormation](https://img.shields.io/badge/IaC-CloudFormation-FF4F8B?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![Secrets Manager](https://img.shields.io/badge/Secrets%20Manager-injected%20password-DD344C?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![Deliverables](https://img.shields.io/badge/deliverables-8%2F8-2EA043?style=for-the-badge)**
**![Teardown](https://img.shields.io/badge/teardown-verified-2EA043?style=for-the-badge)**

---

## **Lab Overview**

**What the lab does.** `scripts/deploy.sh` builds the image, pushes it to an immutable ECR repository, and deploys `infra/gate02.yaml`. The stack has its own VPC, NAT gateway, ALB, ECS cluster and service, RDS instance, Secrets Manager secret, IAM roles, and logs. It does not reuse or change Lab 02's resources.

```text
Student public IP/32
       |
ALB: HTTP :80 /ready (2 public subnets in different AZs)
       |
ECS service desired=2 (2 private subnets, NO public IP)
       |                        |                      |
 FastAPI/GnuCOBOL         CloudWatch Logs           ECR (image via NAT)
       |
 RDS PostgreSQL :5432 (private-only; DB SG allows ECS task SG)
       |
 Private persistent storage, encrypted at rest

Secrets Manager --(ECS execution role injects DB_PASSWORD)--> tasks

One-off ECS migration task --> CREATE TABLE and seed-once synthetic accounts
```

**What it builds on.** [Gate 01](../seir_lab03_gate01/README.md) ran the same schema and application against local PostgreSQL. Gate 02 starts an independent synthetic dataset and does not import the local database. The Gate 01 source, tests, and Compose file are kept here for comparison.

**Why it matters.** An ECS task is disposable, but the ledger must not be. This gate proves that stopping a task leaves every balance intact, because the data lives on RDS storage with its own lifecycle.

**Scope.** Classroom synthetic data, not a real banking system. The lab uses HTTP with a single `/32` allowlist, one NAT gateway, non-rotating password injection, a Single-AZ RDS instance, and the RDS master user. HTTPS, identity authorization, a non-master database user, secret rotation, Multi-AZ, point-in-time recovery, and automated backups are later hardening work.

**Learning objectives.**

1. Explain why an ECS task can be disposable while its RDS data persists.
2. Build an immutable GnuCOBOL + FastAPI image and store it in Amazon ECR.
3. Provision RDS PostgreSQL in private subnets, encrypted at rest, with public access disabled.
4. Restrict database port 5432 to the ECS task security group, and API port 8080 to the ALB security group.
5. Explain the ECS execution role, which pulls the image and injects the secret, versus the task role, which deliberately has no policies here.
6. Bootstrap the synthetic schema with a one-off migration ECS task.
7. Verify atomic debit and credit, idempotent replay, and balance conservation through the ALB.
8. Clean up explicitly, knowing that deleting RDS destroys the synthetic ledger.

**Course source.** [**SEIR-Foundations `module3/seir_module3_lab03_gate02`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/seir_module3_lab03_gate02).

**Status.** Complete. The evidence run was 2026-12-07 from 04:20 to 04:49 UTC in `us-east-1` as stack `seir-m3-lab03-gate02`. All 8 deliverables were met and every lab resource was deleted. On 2026-12-20 the template moved to PostgreSQL 16.16. A redeployed stack was upgraded in place from 16.13 to 16.16, later used as the Project 04 baseline, and deleted the same day.

---

## **Requirements**

| **Tool**             | Used for                                                                                                                   |
| -------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| **AWS account**      | A dedicated sandbox in a region with at least two AZs that offers `db.t3.micro`                                            |
| **AWS CLI v2**       | Identity checks, deploy, migration, verification, evidence collection, and cleanup                                         |
| **AWS Console**      | Evidence screenshots: ECR, CloudFormation, RDS, security groups, ECS, target groups, Secrets Manager metadata, and cleanup |
| **CloudFormation**   | `infra/gate02.yaml` owns the VPC, NAT, ALB, ECS, RDS, IAM, Secrets Manager secret, and logs                                |
| **Docker Desktop**   | `linux/amd64` image build and the unit tests in a Python 3.12 container                                                    |
| **Python 3**         | Helper commands in Git Bash                                                                                                |
| **Git and Git Bash** | Every command in this gate                                                                                                 |
| **curl**             | Public IP lookup and API calls through the ALB                                                                             |

IAM permissions needed: CloudFormation, ECR, ECS, IAM and `iam:PassRole`, RDS, VPC and EC2, Elastic Load Balancing, CloudWatch Logs, Secrets Manager, and creating the ECS service-linked role if it is missing. No Terraform is used.

---

## **Project Structure**

```text
seir_lab03_gate02/
├── app/
│   ├── main.py                  Unchanged public API plus RDS connection settings
│   ├── ledger.py                Transfer posting and database readiness
│   └── migrate.py               Idempotent one-off migration entrypoint
├── cobol/
│   └── finance.cbl              Unchanged financial calculations
├── db/
│   └── 001_schema.sql           Accounts, transfers, ledger entries, synthetic seed accounts
├── docs/
│   ├── RUNBOOK.md               Windows / Git Bash checklist with expected output
│   └── images/                  Redacted console screenshots
├── evidence/
│   ├── 00-identity-and-prechecks.txt ... 09-cleanup.txt
│   └── EVIDENCE.md              Deliverable index and key results
├── infra/
│   └── gate02.yaml              CloudFormation stack, PostgreSQL 16.16
├── scripts/
│   ├── deploy.sh                Account guardrails, immutable ECR image, stack create
│   ├── migrate.sh               One-off migration task with exit-code check
│   ├── verify_aws.sh            Private RDS, task counts, ALB health, transaction checks
│   ├── collect_evidence.sh      Read-only evidence for deliverables 2-4
│   ├── cleanup_aws.sh           Deletes the named stack and tagged ECR repository
│   └── verify.sh                Gate 01 local smoke test
├── tests/                       Gate 01 tests and Gate 02 connection-shape tests
├── compose.yaml                 Gate 01 local Compose environment, not used in AWS
├── Dockerfile
├── README.md                    This file
└── student_readme_gate02.md     Original course README
```

---

## **Steps Used to Complete This Lab**

The full checklist with expected output is in [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

1. **Set the variables and confirm the account.** Never use `0.0.0.0/0`. The ALB is HTTP only, so do not put secrets in URLs or request bodies.

   ```bash
   export AWS_REGION=us-east-1
   export STACK_NAME=seir-m3-lab03-gate02
   export ECR_REPO=seir-m3-lab03-gate02
   export ALLOWED_CIDR='REPLACE_WITH_YOUR_PUBLIC_IPV4/32'
   aws sts get-caller-identity
   ```

2. **Run the local checks.** Result: 15 unit tests passed and the template validated. Confirm the pinned PostgreSQL version is still offered before deploying.

   ```bash
   python3 -m unittest discover -s tests -v
   aws cloudformation validate-template --template-body file://infra/gate02.yaml --region "$AWS_REGION"
   aws rds describe-orderable-db-instance-options --engine postgres --engine-version 16.16 \
     --db-instance-class db.t3.micro --region "$AWS_REGION" --query 'length(OrderableDBInstanceOptions)'
   ```

3. **Deploy.** Billing starts here. The script refuses existing stack or repository names, creates the immutable ECR repository, builds and pushes the image, pins its digest, and creates the stack. Result: 34 resources `CREATE_COMPLETE` in about 8 minutes.

   ```bash
   export CONFIRM_ACCOUNT_ID='YOUR_12_DIGIT_ACCOUNT_ID'
   export GATE01_VALIDATED=yes
   export ACK_COSTS=yes
   bash scripts/deploy.sh
   ```

4. **Initialize the schema.** App startup does not seed the database. The migration task runs `python -m app.migrate`, applies `db/001_schema.sql`, and creates accounts 1001 and 1002 with $1,000.00 and $500.00. Result: task `STOPPED` with `exitCode 0` and `SCHEMA_MIGRATION_OK` in its log.

   ```bash
   export ACK_MIGRATE=yes
   bash scripts/migrate.sh
   ```

5. **Collect the infrastructure evidence.** The read-only helper records the ECR settings and digest, the stack resources, RDS privacy and encryption, subnet routes, Secrets Manager metadata only, and every security group rule. It ends with an automated `CHECK: ... PASS` for the database security group.

   ```bash
   bash scripts/collect_evidence.sh
   ```

6. **Verify ECS, the ALB, RDS, and the ledger API.** Result: PASS. 2 desired, 2 running, 0 pending, two healthy targets, and a $1.25 transfer whose replay changed nothing.

   ```bash
   bash scripts/verify_aws.sh 2>&1 | tee evidence/06-verify-aws.txt
   ```

7. **Transfer, replay, and rejection through the ALB.** Result: the $25.00 transfer returned `replayed:false` and its identical replay `replayed:true`. The same ID with 30.00 returned 409, and a 5000.00 overdraft returned 409. Balances moved once, to 973.75 and 526.25, and the sum stayed 1500.00.

8. **Prove persistence across task replacement.** Stop one service task and let ECS replace it. Result: the service went 2/1/0, then 2/1/1, then 2/2/0 with two healthy targets after about 90 seconds. Balances were 973.75 and 526.25 before and after, on the same RDS instance.

9. **Take the console screenshots.** Never click *Retrieve secret value* in Secrets Manager. Filter the ECR list to `seir-m3-lab03` so other repository URIs are not captured.

10. **Clean up and redact.** See [Teardown](#teardown). Redact the account ID, IAM user name and ID, public IP, console header, and any ARN that contains the account ID.

---

## **Artifacts**

The run was 2026-12-07, 04:20–04:49 UTC. All evidence is redacted, and the database password was never retrieved or displayed. The full index is [`evidence/EVIDENCE.md`](evidence/EVIDENCE.md).

| **#** | Deliverable                                                              | Text evidence                                                                                                                        | Screenshots   |
| ----- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------ | ------------- |
| **1** | AWS identity, account, and region                                        | [`00-identity-and-prechecks.txt`](evidence/00-identity-and-prechecks.txt)                                                            | —             |
| **2** | ECR immutable image digest and stack resource list                       | [`01-deploy.txt`](evidence/01-deploy.txt), [`02-ecr-digest-and-stack-resources.txt`](evidence/02-ecr-digest-and-stack-resources.txt) | 01, 02        |
| **3** | RDS metadata proving private access and encryption                       | [`03-rds-private-encrypted.txt`](evidence/03-rds-private-encrypted.txt)                                                              | 03a, 03b, 07  |
| **4** | Database accepts only the ECS task security group on 5432                | [`04-security-groups.txt`](evidence/04-security-groups.txt)                                                                          | 04            |
| **5** | Migration task `STOPPED` with `exitCode=0` and `SCHEMA_MIGRATION_OK`     | [`05-migration-task.txt`](evidence/05-migration-task.txt)                                                                            | 05a, 05b      |
| **6** | ECS desired and running 2, two healthy ALB IP targets                    | [`06-verify-aws.txt`](evidence/06-verify-aws.txt)                                                                                    | 06a, 06b      |
| **7** | Transfer, replay, balance conservation, and task-replacement persistence | [`06-verify-aws.txt`](evidence/06-verify-aws.txt), [`07-transfer-and-persistence.txt`](evidence/07-transfer-and-persistence.txt)     | 06a, 06b      |
| **8** | Cleanup                                                                  | [`09-cleanup.txt`](evidence/09-cleanup.txt)                                                                                          | 08a, 08b, 08c |

### **Key results**

- **Image.** ECR repository `IMMUTABLE` with scan on push. The task definition runs the image by digest `sha256:4c41b011…72521f`, not by tag.
- **RDS.** `PubliclyAccessible=False`, `StorageEncrypted=True`, PostgreSQL 16.13 for the evidence run, `db.t3.micro`, Single-AZ, backups 0. Both database subnets route `0.0.0.0/0` to the NAT gateway, not the internet gateway.
- **Security groups.** The ALB security group allows TCP 80 from the student `/32` only. The task security group allows TCP 8080 from the ALB security group only. The database security group has exactly one rule, TCP 5432 from the task security group, with no CIDR ranges.
- **Transfer.** `d634bc5c-aea9-4e95-8964-fff7adfad644`, $25.00, posted once and replayed safely.

### **Screenshots**

#### **01: ECR image, immutable, by digest**

![ECR images list with the gate02 tag and sha256 digest](docs/images/01-ecr-immutable-image-digest.png)

#### **02: CloudFormation stack resources, 34 `CREATE_COMPLETE`**

![CloudFormation Resources tab, 34 resources CREATE_COMPLETE](docs/images/02-cloudformation-stack-resources.png)

#### **03a: RDS connectivity, internet access gateway disabled**

![RDS Connectivity and security tab showing Internet access gateway Disabled](docs/images/03a-rds-connectivity-no-internet-access.png)

#### **03b: RDS configuration, encryption enabled**

![RDS Configuration tab showing engine 16.13 and Encryption Enabled](docs/images/03b-rds-configuration-encrypted.png)

#### **04: RDS security group, inbound only from the ECS task security group**

![RDS security group rules: one inbound rule from the task security group](docs/images/04-rds-security-group-rules.png)

#### **05a: Migration task stopped with exit code 0**

![ECS migration task Stopped, Exit code 0](docs/images/05a-migration-task-stopped-exit-0.png)

#### **05b: Migration log `SCHEMA_MIGRATION_OK`**

![CloudWatch log stream with SCHEMA_MIGRATION_OK](docs/images/05b-migration-log-schema-migration-ok.png)

#### **06a: ECS service, 2 running, replaced task deactivating**

![ECS service tasks: two Running, the stopped one Deactivating](docs/images/06a-ecs-service-tasks.png)

#### **06b: Target group, 2 healthy, old target draining**

![Target group registered targets: two Healthy, one Draining](docs/images/06b-target-group-healthy-targets.png)

#### **07: Secrets Manager, metadata only**

![Secrets Manager secret details with the ARN redacted and the value not retrieved](docs/images/07-secrets-manager-metadata-only.png)

#### **08a: Cleanup, stack `DELETE_COMPLETE`**

![CloudFormation deleted stacks filter: seir-m3-lab03-gate02 DELETE_COMPLETE](docs/images/08a-cleanup-stack-delete-complete.png)

#### **08b: Cleanup, no RDS databases**

![RDS Databases (0)](docs/images/08b-cleanup-rds-no-databases.png)

#### **08c: Cleanup, ECR repository deleted**

![ECR private repositories filtered to seir-m3-lab03: no matches](docs/images/08c-cleanup-ecr-repo-deleted.png)

---

## **Teardown**

Deletion is irreversible. It removes the Single-AZ RDS instance and every synthetic balance and transfer, with no final snapshot and no automated backup.

1. **Delete the stack and its tagged ECR repository.** The script deletes only its named stack and the ECR repository carrying its ownership tag. It took about 10 minutes.

   ```bash
   export ACK_PERMANENT_DELETE=yes
   export CONFIRM_ACCOUNT_ID='YOUR_12_DIGIT_ACCOUNT_ID'
   bash scripts/cleanup_aws.sh 2>&1 | tee evidence/09-cleanup.txt
   ```

2. **Check for leftovers.** After the 2026-12-07 cleanup there was no stack, ECR repository, RDS instance, NAT gateway, Elastic IP, load balancer, lab ECS cluster, lab VPC, or database secret. Screenshots 08a–08c show the same.

3. **Redact the evidence** after cleanup, because the cleanup output also contains the account ID.

The 2026-12-20 redeploy was torn down with `aws cloudformation delete-stack` after Project 04 finished. A read-only check afterward found no SEIR stacks, RDS instances, load balancers, NAT gateways, or Elastic IPs.

---

## **Lessons Learned**

**a. Relevance to the customer.**

- **Compute is replaceable, data is not.** Stopping a task changed no balance, because the ledger lives on RDS storage outside the ECS service.
- **The database is private.** RDS has no public access, its subnets route only through NAT, and it accepts connections only from the task security group.
- **No password in code.** The execution role injects the password from Secrets Manager at task start, and the console evidence shows metadata only.
- **Schema changes are a deliberate step.** A one-off migration task creates the schema, so a normal app start never alters the database.

**b. Struggles.**

- **Retired engine version.** The template pinned PostgreSQL 16.10, which RDS no longer offers in us-east-1, so the stack would roll back. It was pinned to 16.13 for the evidence run, and on 2026-12-20 to 16.16, with an in-place upgrade that caused about 30 seconds of `/db/ready` 503 and no balance change.
- **Create-only stack.** The scripts refuse an existing stack or repository, so a failed attempt has to be cleaned up before redeploying, and a changed public IP means a full redeploy.
- **Tests on Windows.** Running the unit tests with Windows Python failed with `ModuleNotFoundError`, so they ran in the Docker test command instead.
- **Redaction.** Screenshots had to hide the console header and every ARN, and the ECR list had to be filtered so other repositories' URIs did not appear.

**c. Teardown and savings.** The NAT gateway, ALB, RDS instance, and two Fargate tasks bill by the hour. The evidence run lasted from 04:20 to 04:49 UTC, about half an hour, and cleanup removed everything. The challenge was the permanent data loss: there is no snapshot, so all evidence had to be exported before `cleanup_aws.sh` ran. The later Project 04 redeploy was also torn down on 2026-12-20, leaving nothing billing.

---

## **References**

### **AWS documentation**

- [**Pass Secrets Manager secrets through Amazon ECS environment variables**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html): how the execution role injects `DB_PASSWORD`.
- [**AWS::RDS::DBInstance**](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-rds-dbinstance.html): CloudFormation reference for the database.
- [**Use an Application Load Balancer for Amazon ECS**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/alb.html): ALB target groups and the ECS service.
- [**Upgrading the PostgreSQL DB engine for Amazon RDS**](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_UpgradeDBInstance.PostgreSQL.html): the minor-version upgrade from 16.13 to 16.16.
- [**Amazon ECS task execution IAM role**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html)

### **GitHub repositories**

- [**BalericaAI/SEIR-Foundations `module3/seir_module3_lab03_gate02`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/seir_module3_lab03_gate02): course starter package.

---

## **Troubleshooting**

### **a. Programs that failed during the lab**

| **Symptom**                                                             | Cause and fix                                                                                                                           |
| ----------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| **Stack rolls back at `Database` with "Cannot find version 16.x"**      | The pinned minor version was retired. Delete the `ROLLBACK_COMPLETE` stack and the ECR repository, update `EngineVersion`, and redeploy |
| **`Stack already exists` or `Dedicated ECR repository already exists`** | A leftover from an earlier attempt. Inspect it, then run cleanup before redeploying                                                     |
| **Unit tests fail with `ModuleNotFoundError`**                          | They ran under Windows Python. Use the Docker test command from runbook Step 1                                                          |
| **AWS CLI `ParamValidation` or `Bad value for --query`**                | A JMESPath typo. Copy the command exactly. Git Bash keeps single-quoted backticks intact                                                |

### **b. Misconfiguration and version differences**

| **Symptom**                                          | Cause and fix                                                                                                                                    |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| **`ALLOWED_CIDR must be the actual public IPv4/32`** | Rerun the `export ALLOWED_CIDR=...` line                                                                                                         |
| **`curl` to the ALB times out**                      | Your public IP changed. The stack is create-only, so clean up and redeploy with the new IP                                                       |
| **`CannotPullContainerError`**                       | ECR permissions, the NAT route, or the image digest. Check the task's stopped reason                                                             |
| **`ResourceInitializationError`**                    | Secrets Manager permission or the NAT path. Check the execution role and the private route table                                                 |
| **`/ready` 200 but `/db/ready` 503**                 | COBOL is fine but RDS is unreachable. Check RDS status, the database security group, and the app logs. The ALB deliberately checks `/ready` only |
| **`404 account not found`**                          | The migration has not run or failed. Repeat the migration step                                                                                   |

### **c. Commands used to troubleshoot**

| **Purpose**                      | Command                                                                                                                                |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| **Which account is active**      | `aws sts get-caller-identity`                                                                                                          |
| **Your public IPv4**             | `curl -fsS https://checkip.amazonaws.com`                                                                                              |
| **Engine version still offered** | `aws rds describe-db-engine-versions --engine postgres --engine-version 16 --default-only --query 'DBEngineVersions[0].EngineVersion'` |
| **RDS status**                   | `aws rds describe-db-instances --region "$AWS_REGION" --query 'DBInstances[].DBInstanceStatus'`                                        |
| **First stack failure**          | `aws cloudformation describe-stack-events --stack-name "$STACK_NAME" --region "$AWS_REGION"`                                           |
| **Why a task stopped**           | `aws ecs describe-tasks --cluster <cluster> --tasks <task-arn> --region "$AWS_REGION"`                                                 |
| **Recent application logs**      | `aws logs tail <log-group> --since 30m --region "$AWS_REGION"`                                                                         |

---

## **Author and Contributors**

| **Role**           | **Name**                                    |
| ------------------ | ------------------------------------------- |
| **Author**         | T.I.Q.S.                                    |
| **Group Leader**   | John Sweeney                                |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack    |
| **Cloud Platform** | AWS                                         |
| **Lab**            | Module 3 / Lab 03 / Gate 02                 |
| **Project**        | Private RDS PostgreSQL + ECS Fargate ledger |
| **Version**        | 1.1                                         |
| **Last Updated**   | December 20, 2026                           |

**Contributors:**

- **T.I.Q.S.:** deployment, migration, verification, persistence exercise, evidence and redaction, the PostgreSQL 16.16 upgrade, cleanup, and this record.
- **SEIR Foundations instructors:** lab design, starter package, and acceptance criteria.
