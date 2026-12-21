# **Lab 03 Gate 02 — Evidence**

**Student:** T.I.Q.S.
**Run:** 2026-12-07, 04:20–04:49 UTC, `us-east-1`, stack `seir-m3-lab03-gate02`
**Result:** all 8 deliverables met; every lab resource deleted at the end.

All evidence is redacted: AWS account ID, IAM user name and ID, the allowlisted public IP, and the console header (account name and ID). ARNs that contain the account ID are blacked out in screenshots. The database password was never retrieved or displayed.

---

## **Deliverables**

| **#** | Deliverable                                                                     | Text evidence                                                                                                      | Screenshots   |
| ----- | ------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | ------------- |
| **1** | AWS identity/account and region                                                 | [`00-identity-and-prechecks.txt`](00-identity-and-prechecks.txt)                                                   | —             |
| **2** | ECR immutable image digest and stack resource list                              | [`01-deploy.txt`](01-deploy.txt), [`02-ecr-digest-and-stack-resources.txt`](02-ecr-digest-and-stack-resources.txt) | 01, 02        |
| **3** | RDS metadata proving private access and encryption                              | [`03-rds-private-encrypted.txt`](03-rds-private-encrypted.txt)                                                     | 03a, 03b, 07  |
| **4** | DB accepts only the ECS task SG on 5432                                         | [`04-security-groups.txt`](04-security-groups.txt)                                                                 | 04            |
| **5** | Migration task STOPPED with `exitCode=0` and `SCHEMA_MIGRATION_OK`              | [`05-migration-task.txt`](05-migration-task.txt)                                                                   | 05a, 05b      |
| **6** | ECS desired/running = 2, two healthy ALB IP targets                             | [`06-verify-aws.txt`](06-verify-aws.txt)                                                                           | 06a, 06b      |
| **7** | Transfer, idempotent replay, balance conservation, task-replacement persistence | [`06-verify-aws.txt`](06-verify-aws.txt), [`07-transfer-and-persistence.txt`](07-transfer-and-persistence.txt)     | 06a, 06b      |
| **8** | Cleanup                                                                         | [`09-cleanup.txt`](09-cleanup.txt)                                                                                 | 08a, 08b, 08c |

---

## **Key results**

- **Prechecks:** 15 local unit tests passed and the template validated. The template pinned PostgreSQL `16.10`, which RDS no longer offers in us-east-1, so it was changed to `16.13` (the current default 16.x) before deploying.
- **Image:** ECR repository `IMMUTABLE` with scan-on-push. The task definition runs the image by digest `sha256:4c41b011…72521f`, not by tag.
- **Stack:** 34 resources, all `CREATE_COMPLETE`, in about 8 minutes.
- **RDS:** `PubliclyAccessible=False`, `StorageEncrypted=True`, PostgreSQL 16.13, `db.t3.micro`, Single-AZ, backups 0. Both of its subnets route `0.0.0.0/0` to the NAT gateway, not the internet gateway.
- **Security groups:** ALB SG allows TCP 80 from the student `/32` only. Task SG allows TCP 8080 from the ALB SG only. DB SG has exactly one rule, TCP 5432 from the task SG, with no CIDR ranges (automated check PASS).
- **Migration:** one-off task ran `python -m app.migrate`, stopped with `exitCode 0` (`EssentialContainerExited`), and logged `SCHEMA_MIGRATION_OK`.
- **verify_aws.sh:** PASS. ECS 2 desired / 2 running / 0 pending, 2 healthy targets, $1.25 transfer posted and its replay changed nothing (balances 998.75 / 501.25).
- **Transfer through the ALB:** $25.00 transfer `d634bc5c-aea9-4e95-8964-fff7adfad644` returned `replayed:false`; the identical replay returned `replayed:true`; the same ID with 30.00 returned **409**; a 5000.00 overdraft returned **409**. Balances moved once, to 973.75 / 526.25, and the sum stayed 1500.00.
- **Task replacement:** stopped one service task (`8e420f58…`). ECS started `d7cadf38…`; the service went 2/1/0 → 2/1/1 → 2/2/0 with 2 healthy targets after about 90 seconds. Balances were 973.75 / 526.25 before and after, on the same RDS instance (unchanged create time).
- **Cleanup:** `cleanup_aws.sh` finished in about 10 minutes. Afterwards no stack, ECR repository, RDS instance, NAT gateway, Elastic IP, load balancer, lab ECS cluster, lab VPC or DB secret remained.

---

## **Why task replacement does not destroy the data**

The ECS task is disposable compute: it holds no ledger state, only a connection to RDS built from environment variables and the injected secret. Balances, transfers and ledger entries live on the RDS instance's encrypted storage, which has its own lifecycle outside the ECS service. When a task stops, the ECS service scheduler starts a replacement from the same task definition; the new task connects to the same database endpoint and reads the same rows. Only deleting the RDS instance (here, the stack cleanup with no snapshot) destroys the data.

---

## **Screenshots**

### **01 — ECR image (immutable, by digest)**
![ECR images list with the gate02 tag and sha256 digest](../docs/images/01-ecr-immutable-image-digest.png)

### **02 — CloudFormation stack resources (34, CREATE_COMPLETE)**
![CloudFormation Resources tab, 34 resources CREATE_COMPLETE](../docs/images/02-cloudformation-stack-resources.png)

### **03a — RDS connectivity: available, internet access gateway disabled**
![RDS Connectivity and security tab showing Internet access gateway Disabled](../docs/images/03a-rds-connectivity-no-internet-access.png)

### **03b — RDS configuration: PostgreSQL 16.13, encryption enabled**
![RDS Configuration tab showing engine 16.13 and Encryption Enabled](../docs/images/03b-rds-configuration-encrypted.png)

### **04 — RDS security group: inbound only from the ECS task SG**
![RDS security group rules: one inbound rule from the task security group](../docs/images/04-rds-security-group-rules.png)

### **05a — Migration task stopped with exit code 0**
![ECS migration task Stopped, Exit code 0](../docs/images/05a-migration-task-stopped-exit-0.png)

### **05b — Migration log: SCHEMA_MIGRATION_OK**
![CloudWatch log stream with SCHEMA_MIGRATION_OK](../docs/images/05b-migration-log-schema-migration-ok.png)

### **06a — ECS service: 2 running, replaced task deactivating**
![ECS service tasks: two Running, the stopped one Deactivating](../docs/images/06a-ecs-service-tasks.png)

### **06b — Target group: 2 healthy, old target draining**
![Target group registered targets: two Healthy, one Draining](../docs/images/06b-target-group-healthy-targets.png)

### **07 — Secrets Manager: metadata only, value never retrieved**
![Secrets Manager secret details with the ARN redacted and the value not retrieved](../docs/images/07-secrets-manager-metadata-only.png)

### **08a — Cleanup: stack DELETE_COMPLETE**
![CloudFormation deleted stacks filter: seir-m3-lab03-gate02 DELETE_COMPLETE](../docs/images/08a-cleanup-stack-delete-complete.png)

### **08b — Cleanup: no RDS databases**
![RDS Databases (0)](../docs/images/08b-cleanup-rds-no-databases.png)

### **08c — Cleanup: ECR repository deleted**
![ECR private repositories filtered to seir-m3-lab03: no matches](../docs/images/08c-cleanup-ecr-repo-deleted.png)
