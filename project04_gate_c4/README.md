# **SEIR Foundations — Module 3 / Project 04 / Gate C4**

---

## **ECS Fargate + LangGraph PostgreSQL checkpoint recovery**

**Status:** Implementation package for deployment and classroom verification; NOT a confirmed AWS deployment. Jira M3-5 / Gate C4. Synthetic incidents only.

### **Core invariant**

- LangGraph is the sole lifecycle controller (checkpoint, human interrupt, resume).
- CrewAI runs as a bounded specialist-report producer when explicitly selected; default `deterministic` makes the exercise repeatable. `scripts/build_push.sh` installs CrewAI unless `ENABLE_CREWAI=false`. Live `crewai` mode still needs a properly scoped model identity and provider validation.
- Pydantic validates events, reports, and review decisions.
- No MCP tool or agent may update the bank ledger. The incident Fargate task has **no bank RDS security-group access, banking database credentials, or banking API tools**.
- The workflow checkpointer has its **own private RDS PostgreSQL database instance** with a dedicated `workflow_app` role. The database master credential exists only in a one-off provisioning task.
- ECS operator actions use AWS IAM `RunTask`; the **human reviewer string is NOT itself verified** in this gate. Before accepting human approval for actual remediation, implement signed operator identity + policy checks. This gate only approves case closure; it never executes remediation or money movement.

### **Topology**

```text
Authorized AWS operator (IAM)
          |
          |  ECS RunTask
          v
C4 Fargate one-off process
          |
          v
LangGraph StateGraph
          |
          +--------------------------------+
          |                                |
          v                                v
C2 bounded specialists            PostgresSaver
deterministic or CrewAI                    |
          |                                v
          v                  seir_workflows / workflow_app
Pydantic report

B3 private MCP/OPA bank access continues to exist independently. C4's validated
fixture investigation is not yet a live MCP evidence ingestion pipeline.
```

**Why one-off tasks?** No publicly reachable C4 API is needed for a first durable-state lab. Start, inspect, and resume each launch a fresh isolated ECS task. Logs go to CloudWatch. Checkpoints survive task replacement.

### **Prerequisites**

- Lab 03 and B3 are already provisioned and independently validated.
- AWS CLI v2, Docker with linux/amd64 support, Python 3.11+; private subnets can retrieve ECR images/Secrets Manager and publish CloudWatch logs (existing NAT or VPC endpoints).
- IAM access for provisioning RDS, IAM roles, Secrets Manager, ECS, and ECR in a **dedicated lab account**.
- Use only synthetic events. RDS and logging cost money. Stack deletion creates a final RDS snapshot; monitor snapshot storage charges.

### **1. Run local contract tests**

```bash
python -m pip install -r requirements.txt
pytest -q
python -m compileall -q common crews workflows
bash -n scripts/*.sh
```

### **2. Build and push immutable image**

```bash
export AWS_REGION=us-east-1
export CONFIRM_ACCOUNT_ID='YOUR_12_DIGIT_ACCOUNT_ID'
export ACK_C4_IMAGE=yes
bash scripts/build_push.sh
# Live CrewAI is installed by default. Use ENABLE_CREWAI=false for a deterministic-only image.
# Copy returned digest-pinned IMAGE_URI value:
export IMAGE_URI='ACCOUNT.dkr.ecr.REGION.amazonaws.com/seir-m3-project04-c4@sha256:...'
```

### **3. Discover your existing Lab03 cluster / VPC / private subnets**

```bash
export C4_STACK=seir-m3-project04-c4
export VPC_ID='vpc-...'
export PRIVATE_SUBNET_A='subnet-...'
export PRIVATE_SUBNET_B='subnet-...'
export ECS_CLUSTER_ARN='arn:aws:ecs:REGION:ACCOUNT:cluster/...'
export GATEWAY_SECURITY_GROUP_ID='sg-...'
export TLS_SECRET_ARN='arn:aws:secretsmanager:REGION:ACCOUNT:secret:...'
export ISSUER_CLIENT_SECRET_ARN='arn:aws:secretsmanager:REGION:ACCOUNT:secret:...'
export D2_CREWAI_SECRET_ARN='arn:aws:secretsmanager:REGION:ACCOUNT:secret:...'
export D2_LANGGRAPH_SECRET_ARN='arn:aws:secretsmanager:REGION:ACCOUNT:secret:...'
export MODEL_API_SECRET_ARN='arn:aws:secretsmanager:REGION:ACCOUNT:secret:...'
export MCP_ISSUER='https://...'
export MCP_AUDIENCE='https://mcp-auth.seir-b3.internal/mcp'
export MCP_JWKS_URL='https://.../jwks.json'
export ACK_C4_COSTS=yes
bash scripts/deploy.sh
```

The CloudFormation template creates a **new private RDS** with managed master password, dedicated app secret, separate provision/runtime roles, a private egress-restricted ECS task SG, the incident log group, and the D2 signed-log groups for crewai, langgraph, and aws. No ALB or public ingress. CloudFormation `DeletionPolicy: Snapshot` protects checkpoint DB contents on stack deletion (not a substitute for backups). Stack create fails if those D2 log-group names already exist.

### **4. Bootstrap the role, then install checkpoint schema**

```bash
export TASK_SG='sg-...' # C4 stack TaskSecurityGroup output
bash scripts/run_task.sh provision
bash scripts/run_task.sh migrate
```

The privileged provisioning task has the RDS master password; normal incident task has *only* workflow_app password. RunTask IAM permissions on ProvisionTask must be **instructor-only**.

### **5. Demonstrate persistent state after ECS process replacement**

```bash
bash scripts/run_task.sh start --event fixtures/incident.json --mode deterministic
bash scripts/run_task.sh inspect --incident-id eb5e6a8c-e025-4515-90be-24130246a9e7
# Start and inspect each run as separate ECS tasks. The HIGH incident must be paused.
# Mint the reviewer token outside the task, then pass it only as REVIEWER_TOKEN.
export REVIEWER_TOKEN='...'
bash scripts/run_task.sh resume --incident-id eb5e6a8c-e025-4515-90be-24130246a9e7 \
  --reject --reviewer classroom-reviewer --rationale 'Need independent evidence'
bash scripts/run_task.sh inspect --incident-id eb5e6a8c-e025-4515-90be-24130246a9e7
```

**Student evidence:** three distinct ECS task ARNs, incident UUID, checkpoint state before and after resumption, logs, no financial actions, and confirmation the workflow RDS remains available. The demo incident UUID can start only once. Use a new UUID for reruns; never delete checkpoints to make a successful result look new.

### **Operational cautions / limitations**

1. For this educational release the CLI uses a per-incident advisory lock to serialize concurrent CLI writers. The checkpointer preserves transitions, but this does not block other, unauthorized code paths; the CLI uses a cooperative PostgreSQL advisory lock per incident to serialize its own writers. This does not prevent deliberately bypassing the CLI or direct checkpoint DB writes; restrict roles and use authenticated approval workflows before production.
2. Existing C2 report generation is deterministic by default; live CrewAI model, B3 MCP evidence ingestion, actual IdP bearer integration, OPA adjudication of closure, and authenticated human reviewer binding are **not completed** in this gate. Do not claim those as passing.
3. `PostgresSaver.setup()` is migration only. Run migrations once before starting the workflow.
4. Persisted state is operational recovery, not an immutable audit log. Add immutable S3 evidence, correlation logs, and approvals under Project 04 Gate D.
5. Pydantic-validated incident evidence in C4 is synthetic. Financial ledger remains entirely separate.
6. The incident runtime is not accessible from the internet, by design. Creating public incident APIs would require complete OIDC+OPA+TLS controls.
7. No generic destroy script provided: deletion of RDS stack/snapshots requires deliberate instructor review.

Student note: caution 2 described the original gate run. Later runs called the live gateway, verified signed denial events, and recorded an OPA closure receipt. The classroom reviewer subject is not instructor signoff. The B3 OPA sidecar was not queried directly.

Source follow-up: the incident task now verifies an externally supplied `REVIEWER_TOKEN` and no longer holds the reviewer client secret. Closure requires the live gateway and uses the verified observer claims. A start whose signed emit fails can be finished with `emit` or a repeated start of the same saved incident, without replaying analysis. These source changes are not a new live deployment.

### **Definition of Done (must be measured in AWS)**

- [x] IAM account and resource scope confirmed.
- [x] C4 stack deployment successful and checkpoint RDS private/encrypted.
- [x] Provision task exits 0; migration outputs CHECKPOINT_SCHEMA_READY.
- [x] Start task stops 0 with AWAITING_REVIEW, inspect task (different ARN) reads same thread.
- [x] Resume task stops 0 with REJECTED and shows `actions_executed=[]`.
- [x] Terminal resume and duplicate start rejected.
- [x] Checkpoint task SG cannot access banking RDS/port 5432; runtime task has no master secret.
- [x] Live optional CrewAI/MCP/OPA integration separately demonstrated before declaring full integration.

---

## **Gate C4 completion record (T.I.Q.S., 2026-12-20)**

**Result: AWS checkpoint recovery checks passed.** Local tests: 44 passed, 0 skipped. The workflow database is a separate private encrypted RDS instance. A HIGH incident paused at `AWAITING_REVIEW`, a later task read the same thread, and reject closed it as `REJECTED` with `actions_executed=[]`. Duplicate start and terminal resume were rejected. The incident task could not open TCP 5432 to the ledger database. No model was called.

The course template does not pin `EngineVersion`. The new workflow database came up as PostgreSQL 18.3. Lab 03 remains the ledger database and was not used for checkpoints.

Reviewer `instructor` is a classroom string. The original checkpoint proof did not run live CrewAI. A later follow-up ran live CrewAI on a new incident. MCP evidence ingestion, IdP binding, and OPA closure checks were not run.

The C4 stack and workflow database were left running. Lab 03 application, A4 bank, and A4 MCP stayed at 0. B3 gateway and bank stayed at 1.

### **Acceptance**

| **#** | Item                                                           | Result                                                                                              |
| ----- | -------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| **1** | Stack deployed; checkpoint RDS private and encrypted           | `seir-m3-project04-c4` is `CREATE_COMPLETE`. Workflow RDS is available, private, and encrypted.     |
| **2** | Provision and migrate succeed                                  | Provision exited 0 with `WORKFLOW_ROLE_READY`. Migrate exited 0 with `CHECKPOINT_SCHEMA_READY`.     |
| **3** | Start pauses; a different task reads the same thread           | Start exited 0 at `AWAITING_REVIEW`. A later inspect task returned the same incident and report.    |
| **4** | Reject closes the case with no financial actions               | Resume exited 0 with `REJECTED`. A later inspect still showed `REJECTED` and `actions_executed=[]`. |
| **5** | Duplicate start and terminal resume are rejected               | Both tasks exited 1. Logs show the existing-incident and terminal-case errors.                      |
| **6** | Incident task cannot reach the ledger and has no master secret | Runtime secrets are only `CHECKPOINT_PASSWORD`. A TCP 5432 probe to the ledger host timed out.      |
| **7** | Live CrewAI, MCP, and OPA integration                          | Demonstrated on 2026-12-21. Signed denial events were verified before specialist analysis.          |

Rows 1 through 6 record the original checkpoint proof. The verified run below records the current incident task.

### **Live CrewAI follow-up (2026-12-21)**

A new incident, `e0ce8949-acaf-4cba-a08d-99f6a01511ba`, used correlation `faa91112-25f5-412b-bd8d-3ffbaef9140a`. The evidence items were copied from the saved OPA `account_access_denied` and MCP `tool_call_blocked` records. Both stayed `verified=false` because this run did not re-verify the signatures. The observed source incident was `e5fffa6f-c71e-4803-ae63-79fb33fd5577`.

The stack stayed `UPDATE_COMPLETE`. The workflow database was not replaced and remained available, private, and encrypted. Incident task revision 3 receives the model key as a secret, along with the checkpoint password and the signing keys. The runtime task still has no master secret. The start task `385c9a6f6c834674bc28aec5bea731a4` exited 0 with `engine=crewai`, overall severity `MEDIUM`, `requires_human_review=false`, and `actions_executed=[]`. The report `produced_at` value `2026-03-22T00:00:00Z` came from the model output. Inspect task `27e8b1b7e384441faece888e6c9eb208` returned the same report. The case completed without human review because the report severity was not HIGH or CRITICAL. No signed CrewAI specialist event was emitted, because emission happens only when the case pauses.

This follow-up does not mean C4 called the MCP gateway, that OPA adjudicated closure, or that reviewer identity is authenticated. That earlier follow-up left acceptance item 7 only partly demonstrated. The D4 verdict stayed `EXTERNAL_REVIEW_REQUIRED`.

### **Live integration run (2026-12-21)**

A new incident, `a7c5fefe-cbf8-49eb-8566-2f40f0ada5fc`, used correlation `be7a422a-e4ad-4656-8faf-40a4ae14754a`. Start used `--live-mcp --mode crewai`. The C4 task called the classroom issuer and the private B3 gateway. The proxy logged `POLICY_DENY` for that correlation, and the bank logs for that correlation were empty.

Start task `acf7c539b2024bea844fe100772d5557` exited 0 at `AWAITING_REVIEW` with `engine=crewai`, severity `LOW`, and `actions_executed=[]`. The case paused because the evidence was a denial. Inspect task `7cf189d472f4411fb29fec9db9e442b7` read the same checkpoint. Resume task `e36801d3c8a84964ae8adf1e7bdda337` verified reviewer subject `classroom-reviewer`, ran the copied OPA policy inside the C4 task, and closed the case as `REJECTED` with `approved=false`. A later inspect task, `b63dbcb897184d679d3a095249c438cd`, read the same terminal checkpoint.

Signed `account_access_denied`, `tool_call_blocked`, `specialist_report`, and `awaiting_review` events matched that incident and correlation. Signature verification against the saved public trust file printed `SIGNATURE_CHECK PASS`.

The specialist input stayed `verified=false`. `classroom-reviewer` is a classroom issuer subject, not an external human identity-provider login and not instructor signoff. The OPA closure check ran inside the C4 task against the copied policy. It was not a second call to the B3 OPA sidecar. Acceptance item 7 is demonstrated with those limits. Instructor signoff remains pending. The D4 verdict stays `EXTERNAL_REVIEW_REQUIRED`.

### **Verified specialist and closure run (2026-12-21)**

A new incident, `a54b4241-b815-4c32-8fa0-e36d9d9547ee`, used correlation `ce6ad137-5b79-4e55-9240-a1aa4e4737d5`. Start used `--live-mcp --mode crewai`. The C4 task called the classroom issuer and the private B3 gateway. Before analysis, it verified signed `token_verified`, `account_access_denied`, and `tool_call_blocked` events for that incident and correlation. The specialist evidence was then stored with `verified=true`. The proxy logged `POLICY_DENY` for that correlation, and the bank logs for that correlation were empty.

Start task `082ddb904c984cfbaf2743c8aaa809cb` exited 0 at `AWAITING_REVIEW` with `engine=crewai`, severity `HIGH`, and `actions_executed=[]`. Inspect task `3cea69352bc944c9a39880be5d67588a` read the same checkpoint. Resume task `cd266f3f880546efabcb2c05e91c3bc5` verified reviewer subject `classroom-reviewer` and recorded a closure receipt. The copied policy allowed account 1001 and denied account 9999. The live gateway did the same. The receipt records `sidecar_queried=false` because the B3 OPA sidecar still listens on loopback only. Resume closed the case as `REJECTED` with `approved=false`. A later inspect task, `2177ec1009e747de9782c4d2ac29e36a`, read the same terminal checkpoint.

Signature verification against the saved public trust file printed `SIGNATURE_CHECK PASS`. `classroom-reviewer` is a classroom issuer subject, not an external human identity-provider login and not instructor signoff. The CrewAI report noted that the specialist packet carries the verified flag and does not contain the signature bytes. Instructor signoff remains pending. The D3 checker flags stay false. The D4 verdict stays `EXTERNAL_REVIEW_REQUIRED`.

Evidence: [**`evidence/c4-live-proof.txt`**](evidence/c4-live-proof.txt), [**`evidence/c4-start.json`**](evidence/c4-start.json), [**`evidence/c4-inspect-awaiting.json`**](evidence/c4-inspect-awaiting.json), [**`evidence/c4-resume-rejected.json`**](evidence/c4-resume-rejected.json), [**`evidence/c4-inspect-rejected.json`**](evidence/c4-inspect-rejected.json), [**`evidence/c4-crewai-proof.txt`**](evidence/c4-crewai-proof.txt), [**`evidence/c4-crewai-report.json`**](evidence/c4-crewai-report.json), [**`evidence/c4-live-crewai-task.log`**](evidence/c4-live-crewai-task.log), [**`evidence/c4-integration-proof.txt`**](evidence/c4-integration-proof.txt), [**`evidence/c4-integration-result.json`**](evidence/c4-integration-result.json), [**`evidence/c4-verified-proof.txt`**](evidence/c4-verified-proof.txt), and [**`evidence/c4-verified-result.json`**](evidence/c4-verified-result.json).

---

## **Screenshots**

The unit-test and local-run images come from the workstation. The AWS console and live-run images come from a second, disposable deployment on 2026-12-21. Account IDs, the console identity, account-bearing ARNs, security group IDs and local paths are removed. See the [**Artifacts section of the Lab 04 README**](../README.md#artifacts) for how the images were made.

### **1. Unit tests: 44 passed**

![Unit tests: 44 passed](images/01-unit-tests.png)

### **2. Deploy, provision and migrate, each task exiting 0**

![Deploy, provision and migrate, each task exiting 0](images/02-deploy-provision-migrate.png)

### **3. Start pauses at human review, then a separate ECS task reads the same checkpoint (key fields of each task's CloudWatch output)**

![Start pauses at human review, then a separate ECS task reads the same checkpoint (key fields of each task's CloudWatch output)](images/03-start-pauses-and-inspect-recovers.png)

### **4. Reviewer rejects, the case closes, and no financial actions ran (key fields of each task's CloudWatch output)**

![Reviewer rejects, the case closes, and no financial actions ran (key fields of each task's CloudWatch output)](images/04-reject-closes-case.png)

### **5. Workflow database in the RDS console: Publicly accessible is No, in private subnets (AWS console)**

![Workflow database in the RDS console: Publicly accessible is No, in private subnets (AWS console)](images/05-workflow-rds-private.png)

### **6. CloudWatch log of the rejection task, ending with the closure checks (AWS console)**

![CloudWatch log of the rejection task, ending with the closure checks (AWS console)](images/06-cloudwatch-reject-closure-log.png)

### **7. C4 stack overview, CREATE_COMPLETE (AWS console, 2026-12-31)**

![C4 stack overview, CREATE_COMPLETE (AWS console, 2026-12-31)](images/07-c4-stack-info.png)

### **8. C4 stack resources, 18 in total (AWS console, 2026-12-31)**

![C4 stack resources, 18 in total (AWS console, 2026-12-31)](images/08-c4-stack-resources.png)

### **9. Seven stopped C4 tasks, one for each provision, migrate, start, inspect, resume, inspect and live start step (AWS console, 2026-12-31)**

![Seven stopped C4 tasks, one for each provision, migrate, start, inspect, resume, inspect and live start step (AWS console, 2026-12-31)](images/09-ecs-stopped-tasks.png)

### **10. Live CrewAI start exits 0, and the incident and correlation IDs are read from the task's log stream (2026-12-31)**

![Live CrewAI start exits 0, and the incident and correlation IDs are read from the task's log stream (2026-12-31)](images/10-live-crewai-start.png)

### **11. The live CrewAI task's CloudWatch log stream: the report opens with status AWAITING_REVIEW, engine crewai, and the incident and correlation IDs (AWS console, 2027-01-01)**

![The live CrewAI task's CloudWatch log stream: the report opens with status AWAITING_REVIEW, engine crewai, and the incident and correlation IDs (AWS console, 2027-01-01)](images/11-cloudwatch-live-crewai-log.png)

### **12. The saved live task log: 148 lines, eight findings from four specialists, severity LOW, and no actions executed (2027-01-01)**

![The saved live task log: 148 lines, eight findings from four specialists, severity LOW, and no actions executed (2027-01-01)](images/12-live-crewai-log-saved.png)

The live report lists `requires_human_review` as false, but the workflow status is `AWAITING_REVIEW` because the `human_review` node is still pending. The workflow gate, not the model's field, holds the case for a person. The log is saved as [**`evidence/c4-live-crewai-task.log`**](evidence/c4-live-crewai-task.log) because Step 18 of the runbook deletes the C4 log group.
