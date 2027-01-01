# **Project 04 Runbook — Secure Banking MCP Gateway (Windows / Git Bash)**

**Lab:** SEIR Foundations — Module 3, Project 04
**Goal:** Put a private, read-only MCP gateway in front of the Lab 03 synthetic ledger, then prove identity, OPA policy, incident checkpoints, and signed evidence gate by gate.
**AWS needed:** Yes, starting at Gate A4. Lab 03 bills about **$0.15/hour**. After A4 and B3 the earlier run was about **$0.25/hour**, plus the C4 workflow database. Confirm the cost before each deploy. Tear the stacks down when the evidence is saved.
**Written:** 2026-12-31, from the committed scripts in this repository. The same day, every step below was run end to end against a sandbox AWS account, and the clean-output blocks were checked against that run. The one live result that does not pass is explained in Step 16. The stacks are torn down after each run, so this runbook does not claim that anything is running now.

> **Data rule:** synthetic accounts only. Keep tokens, secret values, account IDs, and ledger balances out of saved evidence. Redact account IDs, IAM identity, public IPs, account-bearing ARNs, and local user paths before you keep a capture.

Each step has a **Clean output** table and a **Verify** block. The Clean output table lists what a correct run prints, one row per command or check. Timing, checksums, correlation IDs, task IDs, and generated resource names change from run to run. A pip upgrade notice can also appear before pytest. That notice is not a failure. Verify is the follow-up check that confirms the result. Commands that print results start with a `== heading ==` line from the `show` helper. Verify checks on saved files print one `PASS` or `FAIL` line each. The Clean output tables list only the result lines.

Some messages look like failures and are not:

| **Message you may see**                                   | Where                        | What it means                                                                                                                                                               |
| --------------------------------------------------------- | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`[notice] A new release of pip is available`**          | Only if you run pip yourself | Harmless. Each container upgrades pip first, so the runbook commands do not print it.                                                                                       |
| **`WARNING: Running pip as the 'root' user`**             | Image builds only            | Harmless. The pip runs inside a throwaway container. The runbook commands and issuer scripts pass `--root-user-action=ignore` because the throwaway container runs as root. |
| **`PytestCacheWarning` with `Permission denied`**         | Step 9 (B4)                  | Only if you run pytest yourself without `-p no:cacheprovider`. The container cannot write `.pytest_cache` on the Windows bind mount. The tests still pass.                  |
| **Tracebacks ending in `UnexpectedToolError`**            | Step 2 (A2 proof)            | The proof sends invalid input on purpose. Each traceback is followed by a `PASS` line that confirms the tool refused it.                                                    |
| **`What's next: Debug this container error with Gordon`** | Steps 15 and 16              | A Docker Desktop hint shown after a command exits non-zero. Both steps expect that exit.                                                                                    |
| **`service not ready`**                                   | Step 5 (A4 verify)           | The ECS tasks are still starting. Wait a minute and run `verify.sh` again.                                                                                                  |

---

## **What you are building**

```text
MCP client
  -> private B3 gateway (RS256 JWT, OPA default deny, TLS)
  -> read-only tools get_account_summary and get_transaction_history
  -> private bank adapter (SELECT-only role seir_bank_reader)
  -> Lab 03 RDS PostgreSQL ledger

CrewAI specialists produce a report.
LangGraph owns the incident checkpoint on a separate C4 workflow database.
D1 through D4 bind the signed trace into a hash chain and a capstone assessment.
```

Work stays in gate order. Finish a gate and save its evidence before the next gate starts. Each gate folder keeps the course name. Stay in one Git Bash session so the helper functions below remain defined.

---

## **Prerequisites — check these FIRST**

| **Need**                         | Check                                                                                    |
| -------------------------------- | ---------------------------------------------------------------------------------------- |
| **Git Bash**                     | Open Git Bash. PowerShell has no `python3`.                                              |
| **Docker Desktop, Linux engine** | `docker info --format '{{.OSType}}/{{.Architecture}}'` prints `linux/x86_64`             |
| **AWS CLI v2**                   | `aws sts get-caller-identity` succeeds for the sandbox account                           |
| **Lab 03 Gate 01 files**         | `seir_lab03_gate01/manifest/compose.yaml` and `seir_lab03_gate01/env/.env` exist         |
| **Lab 03 Gate 02 runbook**       | [**`../../seir_lab03_gate02/docs/RUNBOOK.md`**](../../seir_lab03_gate02/docs/RUNBOOK.md) |
| **Region**                       | `us-east-1`                                                                              |

Local gates A2, A3, B2, C2, C3, D1, D2, D3, and D4 cost nothing. Design gates A1, B1, and C1 cost nothing. Gates A4, B3, B4, C4, and the live D3 path need AWS.

On this host, run gate tests in `python:3.12-slim-bookworm`. Host Python does not have the gate packages. Docker bind mounts need a Windows path and `MSYS_NO_PATHCONV=1`. The Windows AWS CLI cannot read Git Bash `/tmp` or `/c/...` paths. Pass `file://` paths from `cygpath -w`. Set `MSYS_NO_PATHCONV=1` before an AWS CLI call whose argument starts with `/aws/`.

**Clean output:**

| **Command**                                            | Expected output |
| ------------------------------------------------------ | --------------- |
| `docker info --format '{{.OSType}}/{{.Architecture}}'` | `linux/x86_64`  |

**Verify:**

```bash
docker info --format '{{.OSType}}/{{.Architecture}}'
test -f ../seir_lab03_gate01/manifest/compose.yaml && test -f ../seir_lab03_gate01/env/.env && echo LAB03_GATE01_FILES_OK
```

The file check prints `LAB03_GATE01_FILES_OK` when both Lab 03 Gate 01 files are present. Run it from `seir_lab04_full`.

---

## **Step 0 — Open Git Bash in the repository**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full

export AWS_REGION=us-east-1
export PROJECT=seir-m3-project04
export BASE_STACK=seir-m3-lab03-gate02
export A4_STACK="$PROJECT-a4"
export B3_STACK="$PROJECT-b3"
export C4_STACK="$PROJECT-c4"
export C4_ECR_REPO="$PROJECT-c4"
export LEGACY_ECR_PREFIX=seir-project04
export ISSUER_FUNCTION="$PROJECT-b3-issuer"
export SECRET_PREFIX=seir/m3/project04
export MCP_AUDIENCE='https://mcp-auth.seir-b3.internal/mcp'
export FIXTURE_INCIDENT_ID=eb5e6a8c-e025-4515-90be-24130246a9e7

aws sts get-caller-identity
```

Confirm the identity is the sandbox account. Leave that output out of saved evidence.

The exported variables name every stack, function, secret prefix, and fixture ID that later steps use, so no command needs a pasted value. They match the names hard-coded in the repository scripts, so do not change a value without changing the scripts too. Variables last only for this Git Bash session. In a new window, paste this block again. Steps that save a value of their own, such as `LIVE_INCIDENT_ID` in Step 13, must be rerun as well.

Define the local helpers once:

```bash
host_pwd() { pwd -W 2>/dev/null || pwd; }

gate_test() {
  MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src \
    -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/src \
    python:3.12-slim-bookworm \
    sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m pytest -q -p no:cacheprovider"
}

stack_resource() {
  aws cloudformation describe-stack-resource --region "$AWS_REGION" \
    --stack-name "$1" --logical-resource-id "$2" \
    --query StackResourceDetail.PhysicalResourceId --output text
}

show() { printf '\n== %s ==\n' "$*"; }

check() {  # check "label" file "text that must appear in the file"
  if grep -qF -- "$3" "$2"; then printf 'PASS  %s\n' "$1"; else printf 'FAIL  %s  (not found in %s)\n' "$1" "$2"; fi
}
```

Each container command upgrades pip first, because a new container starts from the image's older pip. `show` prints a heading above a command's output. `check` prints one `PASS` or `FAIL` line for a text that must appear in a saved file. The Verify blocks use both.

**Clean output:**

| **Command**                   | Expected output                          |
| ----------------------------- | ---------------------------------------- |
| `aws sts get-caller-identity` | JSON with `UserId`, `Account`, and `Arn` |
| Defining the helper functions | Nothing printed                          |

**Verify:**

```bash
show "Identity"
aws sts get-caller-identity --query Account --output text >/dev/null && echo SANDBOX_IDENTITY_OK
show "Variables"
env | grep -E '^(AWS_REGION|PROJECT|BASE_STACK|A4_STACK|B3_STACK|C4_STACK|C4_ECR_REPO|LEGACY_ECR_PREFIX|ISSUER_FUNCTION|SECRET_PREFIX|FIXTURE_INCIDENT_ID)=' | sort
show "Helpers"
type host_pwd gate_test stack_resource show check
```

`SANDBOX_IDENTITY_OK` means the CLI call succeeded. Confirm the account yourself before any deploy. The `env` line prints the eleven variables, one `NAME=value` per line, and none of them is a secret. `type` prints the five helper definitions.

---

## **Step 1 — Gate A1, architecture review**

A1 is a design gate. Read [**`project04_gate_a1/architecture.md`**](../project04_gate_a1/architecture.md) and check the Lab 03 routes. The ledger routes have no application authentication.

```bash
cd ../seir_lab03_gate01
show "Routes in the Lab 03 ledger"
grep -nE "@(app|router)\.(get|post)" app/*.py
show "Authentication matches in ledger.py (0 means none)"
grep -cE "Depends|Authorization|token|api_key" app/ledger.py
```

**Clean output:** the first nine lines come from `grep -nE "@(app|router)\.(get|post)" app/*.py`. The last row comes from the second grep.

| **Check**                                 | Expected output                                             |
| ----------------------------------------- | ----------------------------------------------------------- |
| **Ledger readiness route**                | `app/ledger.py:49:@router.get("/db/ready")`                 |
| **Account read route**                    | `app/ledger.py:59:@router.get("/v1/accounts/{account_id}")` |
| **Transfer route**                        | `app/ledger.py:75:@router.post("/v1/transfers")`            |
| **Health route**                          | `app/main.py:119:@app.get("/health")`                       |
| **Readiness route**                       | `app/main.py:124:@app.get("/ready")`                        |
| **Info route**                            | `app/main.py:132:@app.get("/v1/info")`                      |
| **Interest route**                        | `app/main.py:137:@app.post("/v1/interest")`                 |
| **Loan payment route**                    | `app/main.py:145:@app.post("/v1/loan-payment")`             |
| **Transfer validation route**             | `app/main.py:153:@app.post("/v1/transfer/validate")`        |
| **Authentication matches in `ledger.py`** | `0`                                                         |

The ledger grep prints `0` and exits 1 because there are no matches. That exit is expected.

The last command lists the Lab 03 stack output names when that stack is running. Before Step 4 the stack does not exist, and the command prints `STACK_NOT_DEPLOYED  seir-m3-lab03-gate02 (expected before Step 4)`. That is not an error.

**Verify:** if `seir-m3-lab03-gate02` is already running, confirm its outputs include `ClusterName`, `PrivateSubnetA`, `PrivateSubnetB`, `DatabaseEndpoint`, and `DbSecretArn`. If the stack is down, finish the route review now and confirm those outputs in Step 4.

```bash
show "Lab 03 stack outputs"
if outputs="$(aws cloudformation describe-stacks --region "$AWS_REGION" \
    --stack-name "$BASE_STACK" \
    --query "Stacks[0].Outputs[].OutputKey" --output text 2>&1)"; then
  printf '%s\n' "$outputs" | tr '\t' '\n'
elif [[ "$outputs" == *"does not exist"* ]]; then
  echo "STACK_NOT_DEPLOYED  $BASE_STACK (expected before Step 4)"
else
  printf '%s\n' "$outputs"
fi
```

Record the review in the A1 architecture file. A1 itself makes no AWS change. Leave endpoint values and ARNs out of saved evidence.

---

## **Step 2 — Gate A2, local read-only tools**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_a2
gate_test
bash scripts/a2_live_proof.sh | tee evidence/a2-live-proof.txt
```

The proof starts disposable Compose project `seir-p04-a2`, using the Lab 03 Gate 01 Compose file and `.env`. It removes that disposable stack when it exits.

**Clean output:** the proof runs after pytest and prints the SELECT-only privilege table, then the denial checks.

| **Check**                           | Expected output                                                                                                           |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `gate_test`                         | `10 passed`                                                                                                               |
| **Privileges on `accounts`**        | `select_ t, insert_ f, update_ f, delete_ f`                                                                              |
| **Privileges on `transfers`**       | `select_ t, insert_ f, update_ f, delete_ f`                                                                              |
| **Privileges on `ledger_entries`**  | `select_ f, insert_ f, update_ f, delete_ f`                                                                              |
| **Privilege table size**            | `(3 rows)`                                                                                                                |
| **UPDATE denied**                   | `PASS  UPDATE accounts SET balance_cents = 0 WHERE account_id = 1001  ->  permission denied for table accounts`           |
| **INSERT denied**                   | `PASS  INSERT INTO transfers VALUES (gen_random_uuid(), 1001, 1002, 1, now())  ->  permission denied for table transfers` |
| **DELETE denied**                   | `PASS  DELETE FROM transfers  ->  permission denied for table transfers`                                                  |
| **SELECT on ledger_entries denied** | `PASS  SELECT count(*) FROM ledger_entries  ->  permission denied for table ledger_entries`                               |
| **CREATE TABLE denied**             | `PASS  CREATE TABLE stolen (x int)  ->  permission denied for schema public`                                              |
| **Permitted SELECT**                | `SELECT allowed: accounts rows=2, transfers rows=6`                                                                       |
| **Adapter validation**              | `Adapter checks: PASS`                                                                                                    |
| **Tool list**                       | `PASS  exactly two read-only tools`                                                                                       |
| **Ledger checksum**                 | `PASS  ledger unchanged by the MCP/adapter run`                                                                           |
| **Cleanup**                         | `Disposable stack removed on exit (docker compose down -v, project seir-p04-a2).`                                         |

The proof tests bad input on purpose, so the log contains Python tracebacks that end in `UnexpectedToolError` or `BackendError`. Those are the expected rejections. Each one is followed by a `PASS` line such as `PASS  negative account           isError=True`. A problem shows up as a line that starts with `FAIL`, or as a missing `PASS`.

The proof also prints synthetic tool responses, including balances. Leave those balances out of saved evidence. The transfer checksum changes each run. The BEFORE and AFTER checksum blocks must match.

**Verify:**

```bash
check "Ledger unchanged" evidence/a2-live-proof.txt "PASS  ledger unchanged by the MCP/adapter run"
check "Adapter checks" evidence/a2-live-proof.txt "Adapter checks: PASS"
check "Two read-only tools" evidence/a2-live-proof.txt "PASS  exactly two read-only tools"
```

Each check prints `PASS  <label>`. A `FAIL` line means the saved proof does not contain that line.

---

## **Step 3 — Gate A3, audit telemetry**

```bash
cd ../project04_gate_a3
gate_test
bash scripts/a3_live_proof.sh | tee evidence/a3-live-proof.txt
```

**Clean output:**

| **Check**           | Expected output                                                                                                                         |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `gate_test`         | `20 passed`                                                                                                                             |
| **Normal phase**    | `Phase 'normal': 18 PASS, 0 FAIL`                                                                                                       |
| **Outage error**    | `PASS  safe error: Error executing tool get_account_summary: bank read request failed [DEPENDENCY_UNAVAILABLE] (correlation_id=<uuid>)` |
| **Outage phase**    | `Phase 'outage': 2 PASS, 0 FAIL`                                                                                                        |
| **Audit schema**    | `PASS  23 audit events, all valid AuditEvent with exactly 10 fields`                                                                    |
| **Scan phase**      | `Phase 'scan': 7 PASS, 0 FAIL`                                                                                                          |
| **Ledger checksum** | `PASS  ledger unchanged`                                                                                                                |
| **Saved logs**      | `Audit logs saved: evidence/a3-audit-bank_read.jsonl (15 events), evidence/a3-audit-mcp_gateway.jsonl (8 events)`                       |
| **Cleanup**         | `Disposable stack and runner removed on exit.`                                                                                          |

Correlation IDs in the full proof change each run. The outage phase must contain `DEPENDENCY_UNAVAILABLE`.

**Verify:**

```bash
check "Normal phase" evidence/a3-live-proof.txt "Phase 'normal': 18 PASS, 0 FAIL"
check "Outage reported safely" evidence/a3-live-proof.txt "DEPENDENCY_UNAVAILABLE"
check "Scan phase" evidence/a3-live-proof.txt "Phase 'scan': 7 PASS, 0 FAIL"
check "Ledger unchanged" evidence/a3-live-proof.txt "PASS  ledger unchanged"
```

Each check prints `PASS  <label>`.

---

## **Step 4 — Bring up the Lab 03 baseline**

A4 needs stack `seir-m3-lab03-gate02` with a migrated ledger. If that stack is missing, follow [**Lab 03 Gate 02 runbook**](../../seir_lab03_gate02/docs/RUNBOOK.md) Step 0 through Step 3 (variables, local checks, deploy, migration). Stop before its cleanup step. Run those steps from the `seir_lab03_gate02` folder, then return to `seir_lab04_full`.

```bash
show "Lab 03 baseline stack"
if status="$(aws cloudformation describe-stacks --region "$AWS_REGION" \
    --stack-name "$BASE_STACK" \
    --query 'Stacks[0].StackStatus' --output text 2>&1)"; then
  printf '%s\n' "$status"
elif [[ "$status" == *"does not exist"* ]]; then
  echo "STACK_NOT_DEPLOYED  $BASE_STACK (deploy it with the Lab 03 Gate 02 runbook, Steps 0 to 3)"
else
  printf '%s\n' "$status"
fi
```

**Clean output:**

| **Case**          | Expected output                                                                                      |
| ----------------- | ---------------------------------------------------------------------------------------------------- |
| **Stack ready**   | `CREATE_COMPLETE` or `UPDATE_COMPLETE`                                                               |
| **Stack missing** | `STACK_NOT_DEPLOYED  seir-m3-lab03-gate02 (deploy it with the Lab 03 Gate 02 runbook, Steps 0 to 3)` |

**Verify:** after migration, the Lab 03 runbook prints `Migration exit 0. Schema initialized; database contents persist across ECS replacements.` The migration log contains `SCHEMA_MIGRATION_OK`. Billing for the NAT gateway, ALB, RDS, and Fargate tasks is already running.

---

## **Step 5 — Gate A4, private ECS deployment**

Confirm the cost, then deploy. The script refuses an existing A4 stack or ECR repository.

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_a4
gate_test
bash -n scripts/*.sh

export CONFIRM_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export ACK_A4_PRIVATE_ONLY=yes
export ACK_SYNTHETIC_ONLY=yes
bash scripts/deploy.sh

export ACK_PROVISION_READER=yes
bash scripts/provision.sh
bash scripts/verify.sh
```

Tasks can log 503 until the reader role is provisioned. Provisioning is a separate step on purpose. The template starts both services at `DesiredCount: 1`. They need about a minute after provisioning, so the first `verify.sh` can print `service not ready`. Wait, then run it again. Continue only when both services show `1<TAB>1`. The A4 log groups use generated names. Read the operations group after the one-off tasks stop:

```bash
ops_group="$(stack_resource "$A4_STACK" OpsLogs)"
show "A4 operations log: READ_ROLE_LEAST_PRIVILEGE_OK"
MSYS_NO_PATHCONV=1 aws logs filter-log-events --region "$AWS_REGION" \
  --log-group-name "$ops_group" \
  --filter-pattern READ_ROLE_LEAST_PRIVILEGE_OK \
  --query 'events[].message' --output text | tr '\t' '\n'
```

Repeat that lookup for `READ_ROLE_PROVISIONED` and `A4_PRIVATE_MCP_SMOKE_OK`. A lookup can print the marker more than once, because each `provision.sh` and `verify.sh` run writes its own.

**Clean output:**

| **Command**                                | Expected output                                                                    |
| ------------------------------------------ | ---------------------------------------------------------------------------------- |
| `gate_test`                                | `23 passed`                                                                        |
| `bash -n scripts/*.sh`                     | Nothing printed                                                                    |
| `bash scripts/deploy.sh`                   | `A4 stack deployed. Next: ACK_PROVISION_READER=yes bash scripts/provision.sh`      |
| `bash scripts/provision.sh`, first task    | `Task: <task arn>`                                                                 |
| `bash scripts/provision.sh`, first result  | `exitCode=0 stoppedReason=Essential container in task exited`                      |
| `bash scripts/provision.sh`, second task   | `Task: <task arn>`                                                                 |
| `bash scripts/provision.sh`, second result | `exitCode=0 stoppedReason=Essential container in task exited`                      |
| `bash scripts/provision.sh`, last line     | `Role provision and permission checks exited 0; inspect CloudWatch evidence.`      |
| `bash scripts/verify.sh`, MCP service      | `<mcp service> desired/running: 1<TAB>1`                                           |
| `bash scripts/verify.sh`, bank service     | `<bank service> desired/running: 1<TAB>1`                                          |
| `bash scripts/verify.sh`, first task       | `Task: <task arn>`                                                                 |
| `bash scripts/verify.sh`, first result     | `exitCode=0 stoppedReason=Essential container in task exited`                      |
| `bash scripts/verify.sh`, second task      | `Task: <task arn>`                                                                 |
| `bash scripts/verify.sh`, second result    | `exitCode=0 stoppedReason=Essential container in task exited`                      |
| `bash scripts/verify.sh`, last line        | `A4_VERIFICATION_OK (inspect evidence in CloudWatch)`                              |
| **Operations log markers**                 | `READ_ROLE_PROVISIONED`, `READ_ROLE_LEAST_PRIVILEGE_OK`, `A4_PRIVATE_MCP_SMOKE_OK` |

The two service counts are separated by a tab. `<TAB>` marks that tab. Leave task ARNs and generated service names out of saved evidence.

**Verify:**

```bash
show "A4 stack status"
aws cloudformation describe-stacks --region "$AWS_REGION" \
  --stack-name "$A4_STACK" --query 'Stacks[0].StackStatus' --output text
show "A4 services and smoke tasks"
bash scripts/verify.sh
```

The stack status is `CREATE_COMPLETE` or `UPDATE_COMPLETE`, and verify prints `A4_VERIFICATION_OK`. A4 uses a plaintext hop inside the VPC. That hop is a Gate A training limit. Gate B replaces it.

---

## **Step 6 — Gate B1, identity design**

Read [**`project04_gate_b1/architecture.md`**](../project04_gate_b1/architecture.md). The later gates use RS256 access tokens, audience `https://mcp-auth.seir-b3.internal/mcp`, and no identity provider compiled into the gateway.

**Clean output:**

| **Step**   | Expected result                                                                                                                     |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| **Review** | No command runs. The review records RS256, the audience `https://mcp-auth.seir-b3.internal/mcp`, and the separate classroom issuer. |

**Verify:** the B1 architecture file states those three points. No AWS change.

---

## **Step 7 — Gate B2, local JWT and OPA**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_b2
gate_test
docker build -f ../project04_gate_b3/Dockerfile.opa -t seir-b3-opa ../project04_gate_b3
MSYS_NO_PATHCONV=1 docker run --rm seir-b3-opa test /policies -v
bash scripts/b2_live_proof.sh | tee evidence/b2-live-proof.txt
```

**Clean output:** the pytest warning is the Starlette `httpx` deprecation. Compose progress and a PostgreSQL version line appear before the proof lines.

| **Check**                                                                                 | Expected output                                                                                  |
| ----------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| `gate_test`                                                                               | `22 passed, 1 warning`                                                                           |
| `docker build -f ../project04_gate_b3/Dockerfile.opa -t seir-b3-opa ../project04_gate_b3` | Build progress, no errors                                                                        |
| `docker run --rm seir-b3-opa test /policies -v`                                           | `PASS: 4/4`                                                                                      |
| **Proxy bind**                                                                            | `PASS  proxy bind address is 127.0.0.1`                                                          |
| **MCP upstream bind**                                                                     | `PASS  MCP upstream bind address is 127.0.0.1`                                                   |
| **OPA bind**                                                                              | `PASS  OPA bind address is 127.0.0.1`                                                            |
| **Missing token**                                                                         | `PASS  missing bearer token -> 401`                                                              |
| **Bank audience rejected**                                                                | `PASS  bank audience on MCP request -> 401`                                                      |
| **Expired token**                                                                         | `PASS  expired token -> 401`                                                                     |
| **Wrong account**                                                                         | `PASS  entitled only to 1001, read 1002 -> 403`                                                  |
| **Transfer tool refused**                                                                 | `PASS  transfer_funds -> 400`                                                                    |
| **Authorized read**                                                                       | `PASS  authorized account summary -> 200`                                                        |
| **Not an MCP error**                                                                      | `PASS  authorized account summary is not an MCP error`                                           |
| **No token echo**                                                                         | `PASS  proxy response does not echo the access token`                                            |
| **Loopback upstream**                                                                     | `PASS  loopback MCP upstream still answers without a JWT; exposure control is the loopback bind` |
| **SDK tool list**                                                                         | `PASS  SDK lists exactly the two read tools: get_account_summary,get_transaction_history`        |
| **SDK read 1001**                                                                         | `PASS  SDK get_account_summary for entitled account 1001`                                        |
| **SDK history 1001**                                                                      | `PASS  SDK get_transaction_history for entitled account 1001`                                    |
| **SDK read 1002 denied**                                                                  | `PASS  SDK get_account_summary for account 1002 is denied: MCPError`                             |
| **Bank read count**                                                                       | `PASS  bank adapter received 3 business reads`                                                   |
| **Service token on reads**                                                                | `PASS  every bank business read carried the service token`                                       |
| **No client header on reads**                                                             | `PASS  no bank business read carried the client Authorization header`                            |
| **Audit correlation IDs**                                                                 | `PASS  proxy audit contains correlation IDs`                                                     |
| **Audit has no token**                                                                    | `PASS  proxy audit does not contain the access token`                                            |
| **Audit has no balance**                                                                  | `PASS  proxy audit does not contain account balance or display name`                             |
| **Final line**                                                                            | `B2_LOOPBACK_PROOF_OK`                                                                           |

A valid token can read account 1001, and the unauthorized cases are denied. The B2 issuer is local. The B3 classroom issuer is a later step.

**Verify:**

```bash
check "B2 proof complete" evidence/b2-live-proof.txt "B2_LOOPBACK_PROOF_OK"
show "OPA policy tests"
MSYS_NO_PATHCONV=1 docker run --rm seir-b3-opa test /policies -v
```

The check prints `PASS  B2 proof complete`. The OPA rerun ends with `PASS: 4/4`.

---

## **Step 8 — Gate B3, identity on ECS**

Create fresh signing secrets before the deploy. Each secret value is the base64 encoding of a raw Ed25519 private key. Print only the public key. The public keys currently committed in `project04_gate_c4/trust/d2-public.json` belong to the previous deployment and will not verify a new key set.

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_b3
gate_test
bash -n scripts/*.sh

export CONFIRM_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export B3_TLS_SECRET_NAME="$SECRET_PREFIX/b3/classroom-tls"

create_signing_secret() {
  local name="$1" key_id="$2" source="$3"
  local secret_file public_file
  mkdir -p .local/keys
  secret_file="$PWD/.local/keys/secret.b64"
  public_file="$PWD/.local/keys/public.b64"
  python3 - "$(cygpath -w "$secret_file")" "$(cygpath -w "$public_file")" <<'PY'
import base64, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
key = Ed25519PrivateKey.generate()
raw = key.private_bytes(
    encoding=serialization.Encoding.Raw,
    format=serialization.PrivateFormat.Raw,
    encryption_algorithm=serialization.NoEncryption(),
)
open(sys.argv[1], "w", encoding="ascii").write(base64.b64encode(raw).decode("ascii"))
pub = key.public_key().public_bytes(
    encoding=serialization.Encoding.Raw,
    format=serialization.PublicFormat.Raw,
)
open(sys.argv[2], "w", encoding="ascii").write(base64.b64encode(pub).decode("ascii"))
PY
  aws secretsmanager create-secret --region "$AWS_REGION" --name "$name" \
    --secret-string "file://$(cygpath -w "$secret_file")" >/dev/null
  printf '%s %s %s\n' "$source" "$key_id" "$(cat "$public_file")"
  rm -f "$secret_file" "$public_file"
  rmdir .local/keys 2>/dev/null || true
}

mkdir -p .local
: > .local/d2-public-lines.txt
create_signing_secret "$SECRET_PREFIX/live/jwt-signing" jwt.lab-2026-12 jwt | tee -a .local/d2-public-lines.txt
create_signing_secret "$SECRET_PREFIX/live/opa-signing" opa.lab-2026-12 opa | tee -a .local/d2-public-lines.txt
create_signing_secret "$SECRET_PREFIX/live/mcp-signing" mcp.lab-2026-12 mcp | tee -a .local/d2-public-lines.txt
create_signing_secret "$SECRET_PREFIX/live/crewai-signing" crewai.lab-2026-12 crewai | tee -a .local/d2-public-lines.txt
create_signing_secret "$SECRET_PREFIX/live/langgraph-signing" langgraph.lab-2026-12 langgraph | tee -a .local/d2-public-lines.txt
create_signing_secret "$SECRET_PREFIX/live/aws-signing" aws.lab-2026-12 aws | tee -a .local/d2-public-lines.txt

python3 - <<'PY'
import json
from pathlib import Path
rows = []
for line in Path(".local/d2-public-lines.txt").read_text(encoding="ascii").splitlines():
    source, key_id, public = line.split()
    rows.append({"key_id": key_id, "source": source, "public_key_b64": public})
trust = {"keys": [row for row in rows if row["source"] in {"jwt", "opa", "mcp"}]}
Path("../project04_gate_c4/trust/d2-public.json").write_text(json.dumps(trust, indent=2) + "\n", encoding="utf-8")
print("C4_PUBLIC_TRUST_WRITTEN")
PY
```

Keep `.local/d2-public-lines.txt` and the C4 trust file limited to public keys. `.local/` is gitignored. Rebuild the C4 image only after this trust file is written.

Then create TLS, the classroom issuer, and the stack:

```bash
export ACK_B3_EPHEMERAL_TLS=yes
bash scripts/create_lab_tls_secret.sh

export ACK_B3_CLASSROOM_ISSUER=yes
bash scripts/deploy_classroom_issuer.sh
export MCP_ISSUER="$(aws lambda get-function-url-config --region "$AWS_REGION" \
  --function-name "$ISSUER_FUNCTION" --query FunctionUrl --output text)"
export MCP_ISSUER="${MCP_ISSUER%/}"
export MCP_JWKS_URL="${MCP_ISSUER}/jwks.json"

export GATEWAY_CLIENT_SECRET_ARN="$(aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/b3/gateway-client" --query ARN --output text)"
export D2_JWT_SECRET_ARN="$(aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/live/jwt-signing" --query ARN --output text)"
export D2_OPA_SECRET_ARN="$(aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/live/opa-signing" --query ARN --output text)"
export D2_MCP_SECRET_ARN="$(aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/live/mcp-signing" --query ARN --output text)"
export ACK_B3_PRIVATE_ONLY=yes
export ACK_SYNTHETIC_ONLY=yes
bash scripts/deploy.sh

bash scripts/run_negative_smoke.sh
gateway_group="$(stack_resource "$B3_STACK" GatewayLogs)"
show "B3 gateway log: B3_NEGATIVE_SMOKE_OK"
MSYS_NO_PATHCONV=1 aws logs filter-log-events --region "$AWS_REGION" \
  --log-group-name "$gateway_group" --filter-pattern B3_NEGATIVE_SMOKE_OK \
  --query 'events[].message' --output text | tr '\t' '\n'

export ACK_B3_POSITIVE_SMOKE=yes
bash scripts/run_positive_smoke.sh
```

The negative smoke script exits after the task stops and tells you to inspect CloudWatch. The positive smoke script prints the task log itself. The classroom certificate lasts seven days. Rotate it with `ACK_B3_ROTATE_TLS=yes bash scripts/rotate_lab_tls_secret.sh`, then redeploy the B3 tasks so they load the new certificate. The issuer function URL is public so the private tasks can fetch JWKS. Leave that URL out of saved evidence.

The saved B3 proof also recorded an OPA outage: a temporary gateway task revision pointed the sidecar at `127.0.0.1:8199`, the call failed closed, and the service was restored. `run_positive_smoke.sh` automates only the positive mode. Repeat the outage check only with a restore plan, then rerun the positive smoke.

After both smokes pass, retire the legacy A4 MCP service:

```bash
export ACK_RETIRE_A4_MCP=yes
export ACK_B3_POSITIVE_TEST_PASSED=yes
export ACK_B3_NEGATIVE_TEST_PASSED=yes
bash scripts/retire_legacy_a4.sh
bash scripts/verify.sh
```

**Clean output:** the public keys change every run. The issuer script packages its dependencies quietly, so no pip download lines or warnings appear. Leave the issuer URL, the ARNs, and the correlation ID out of saved evidence.

| **Step**                                                   | Expected output                                                                                                                            |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `gate_test`                                                | `68 passed`                                                                                                                                |
| `bash -n scripts/*.sh`                                     | Nothing printed                                                                                                                            |
| **Signing secret `jwt`**                                   | `jwt jwt.lab-2026-12 <public-key>`                                                                                                         |
| **Signing secret `opa`**                                   | `opa opa.lab-2026-12 <public-key>`                                                                                                         |
| **Signing secret `mcp`**                                   | `mcp mcp.lab-2026-12 <public-key>`                                                                                                         |
| **Signing secret `crewai`**                                | `crewai crewai.lab-2026-12 <public-key>`                                                                                                   |
| **Signing secret `langgraph`**                             | `langgraph langgraph.lab-2026-12 <public-key>`                                                                                             |
| **Signing secret `aws`**                                   | `aws aws.lab-2026-12 <public-key>`                                                                                                         |
| **Trust file**                                             | `C4_PUBLIC_TRUST_WRITTEN`                                                                                                                  |
| `bash scripts/create_lab_tls_secret.sh`, certificates      | `<path>/leaf.crt: OK` and `<path>/proxy.crt: OK`                                                                                           |
| `bash scripts/create_lab_tls_secret.sh`, secret            | `arn:aws:secretsmanager:us-east-1:<account>:secret:seir/m3/project04/b3/classroom-tls-<suffix>`                                            |
| `bash scripts/create_lab_tls_secret.sh`, last line         | `Classroom certificate valid 7 days. Rotate and redeploy before expiry; never use as production PKI.`                                      |
| `bash scripts/deploy_classroom_issuer.sh`, status          | `Classroom issuer ready`                                                                                                                   |
| `bash scripts/deploy_classroom_issuer.sh`, issuer          | `MCP_ISSUER=https://<function-url>`                                                                                                        |
| `bash scripts/deploy_classroom_issuer.sh`, JWKS            | `MCP_JWKS_URL=https://<function-url>/jwks.json`                                                                                            |
| `bash scripts/deploy_classroom_issuer.sh`, audience        | `MCP_AUDIENCE=https://mcp-auth.seir-b3.internal/mcp`                                                                                       |
| `bash scripts/deploy_classroom_issuer.sh`, gateway secret  | `GATEWAY_CLIENT_SECRET_ARN=<arn>`                                                                                                          |
| `bash scripts/deploy_classroom_issuer.sh`, reviewer secret | `REVIEWER_CLIENT_SECRET_ARN=<arn>`                                                                                                         |
| `bash scripts/deploy.sh`                                   | `Deployment submitted. Validate B3, then deliberately retire A4 legacy MCP service.`                                                       |
| `bash scripts/run_negative_smoke.sh`                       | `B3 negative smoke task exited zero; inspect CloudWatch for B3_NEGATIVE_SMOKE_OK`                                                          |
| **CloudWatch lookup**                                      | `B3_NEGATIVE_SMOKE_OK: TLS chain and invalid-token rejection verified`                                                                     |
| **Positive smoke: Public CA rejects the lab certificate**  | `PASS  public CA trust rejects the classroom certificate`                                                                                  |
| **Positive smoke: Resource metadata audience**             | `PASS  protected resource metadata advertises the MCP audience`                                                                            |
| **Positive smoke: Missing token**                          | `PASS  missing bearer token -> 401`                                                                                                        |
| **Positive smoke: Bank audience rejected**                 | `PASS  bank audience on MCP request -> 401`                                                                                                |
| **Positive smoke: Expired token**                          | `PASS  expired token -> 401`                                                                                                               |
| **Positive smoke: Forged token**                           | `PASS  forged token -> 401`                                                                                                                |
| **Positive smoke: Authorized read**                        | `PASS  authorized account summary -> 200`                                                                                                  |
| **Positive smoke: Not an MCP error**                       | `PASS  authorized account summary is not an MCP error`                                                                                     |
| **Positive smoke: No token echo**                          | `PASS  proxy response does not echo the access token`                                                                                      |
| **Positive smoke: Correlation ID returned**                | `PASS  authorized response returns a correlation id`                                                                                       |
| **Positive smoke: Correlation ID value**                   | `CORRELATION <correlation-id>`                                                                                                             |
| **Positive smoke: Authorized history**                     | `PASS  authorized transaction history -> 200`                                                                                              |
| **Positive smoke: Unentitled account 9999**                | `PASS  account 9999 -> 403`                                                                                                                |
| **Positive smoke: Compliance reviewer role**               | `PASS  compliance_reviewer -> 403`                                                                                                         |
| **Positive smoke: Transfer tool refused**                  | `PASS  transfer_funds -> 400`                                                                                                              |
| **Positive smoke: SDK tool list**                          | `PASS  SDK lists the two read tools`                                                                                                       |
| **Positive smoke: SDK read 1001**                          | `PASS  SDK get_account_summary for entitled account 1001`                                                                                  |
| **Positive smoke: SDK history 1001**                       | `PASS  SDK get_transaction_history for entitled account 1001`                                                                              |
| **Positive smoke: SDK read 9999 denied**                   | `PASS  SDK get_account_summary for account 9999 is denied: MCPError`                                                                       |
| **Positive smoke: Positive smoke result**                  | `B3_POSITIVE_SMOKE_OK`                                                                                                                     |
| **Positive smoke: Positive smoke task**                    | `B3 positive smoke task exited zero`                                                                                                       |
| `bash scripts/retire_legacy_a4.sh`                         | `A4 MCP scaled to zero. Warning: this deliberately drifts the A4 CloudFormation DesiredCount=1; reconcile before future A4 stack updates.` |
| `bash scripts/verify.sh`, checks                           | `Infrastructure and legacy retirement checks passed.`                                                                                      |
| `bash scripts/verify.sh`, reminder                         | `Still required: IdP-issued positive/negative token tests, MCP tools calls, TLS hostname validation, OPA denial and audit correlation.`    |

**Verify:**

```bash
show "Public signing keys saved (expect 6)"
wc -l .local/d2-public-lines.txt
show "B3 services and A4 retirement"
bash scripts/verify.sh
```

`wc -l` prints `6`. Verify prints a table for each B3 service with running count at least 1, then the two lines above. Both B3 services are running, and the A4 MCP service running count is 0. Retiring A4 creates CloudFormation drift on the A4 stack. Reconcile that drift before any later A4 template update.

---

## **Step 9 — Gate B4, adversarial checks**

B4 does not deploy a new stack. It retests the running B3 stack. `scripts/b4_validate_local.sh` calls host `python`, and this host has no gate packages. Run the same checks in the container:

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_b4
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src \
  -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && mkdir -p evidence && python -m pytest -q -p no:cacheprovider tests --junitxml=evidence/b4-junit.xml && python -m b4.report --junit evidence/b4-junit.xml --output evidence/b4-local-evidence.json"
docker build -f Dockerfile.opa -t seir-b4-opa .
MSYS_NO_PATHCONV=1 docker run --rm seir-b4-opa test /policies -v

export CONFIRM_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
bash scripts/b4_verify_aws_readonly.sh
```

**Clean output:**

| **Command**                                               | Expected output                                                                              |
| --------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| `pytest` and report                                       | `91 passed, 1 warning`                                                                       |
| `python -m b4.report`                                     | `B4 evidence status: PASS, 91 tests, 0 failures, 0 skipped`                                  |
| `docker run --rm seir-b4-opa test /policies -v`           | `PASS: 4/4`                                                                                  |
| `bash scripts/b4_verify_aws_readonly.sh`, gateway         | `GatewayServiceName desired/running: 1<TAB>1`                                                |
| `bash scripts/b4_verify_aws_readonly.sh`, bank            | `BankServiceName desired/running: 1<TAB>1`                                                   |
| `bash scripts/b4_verify_aws_readonly.sh`, legacy A4       | `A4 MCP service count zero. Additional ingress/egress review required.`                      |
| `bash scripts/b4_verify_aws_readonly.sh`, security groups | Three JSON blocks: gateway, bank, client                                                     |
| `bash scripts/b4_verify_aws_readonly.sh`, last lines      | `Manual security review required: ...` and `Also independently test TLS hostname/chain, ...` |

The two service counts are separated by a tab. `<TAB>` marks that tab. The command passes `-p no:cacheprovider` so pytest does not try to write `.pytest_cache` on the Windows bind mount. Without it, pytest prints a harmless `PytestCacheWarning` and leaves a folder that Windows cannot delete. In the security-group JSON, `Ingress` lists the inbound rules and `Egress` lists the outbound rules. Leave group IDs out of saved evidence. Read the inbound rules against this table:

| **Group**   | Inbound rules that must exist        |
| ----------- | ------------------------------------ |
| **Gateway** | TCP 8000 from the client group only  |
| **Bank**    | TCP 8765 from the gateway group only |
| **Client**  | None                                 |

No rule may use a CIDR range, so every `IpRanges` list stays empty. Read each `Egress` rule too, and confirm that you can explain it.

**Verify:**

```bash
check "B4 report result" evidence/b4-local-evidence.json '"result": "PASS"'
show "B4 AWS read-only check"
bash scripts/b4_verify_aws_readonly.sh
```

The JSON result is `PASS`, both B3 services stay running, and the A4 MCP service stays at 0. A green mock suite is a local result. Stop if a bypass, an unexpected allow, or an exposed token appears.

---

## **Step 10 — Gate C1, investigation design**

Read [**`project04_gate_c1/architecture.md`**](../project04_gate_c1/architecture.md). LangGraph is the only component that advances incident status. CrewAI returns a report and leaves the ledger unchanged.

**Clean output:**

| **Step**   | Expected result                                                                                      |
| ---------- | ---------------------------------------------------------------------------------------------------- |
| **Review** | No command runs. The review records that LangGraph owns incident status and CrewAI returns a report. |

**Verify:** the C1 architecture file states that LangGraph owns incident status and CrewAI returns a report. No AWS change.

---

## **Step 11 — Gate C2, deterministic specialists**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_c2
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src -e PYTHONDONTWRITEBYTECODE=1 \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m pytest -q -p no:cacheprovider && python demo.py --mode deterministic && python scripts/c2_local_proof.py"
```

**Clean output:** the demo prints the full JSON report. The four report rows are the fields to check. The proof lines follow.

| **Check**                      | Expected output                                                                             |
| ------------------------------ | ------------------------------------------------------------------------------------------- |
| `pytest`                       | `19 passed`                                                                                 |
| **Demo report: engine**        | `"engine": "deterministic"`                                                                 |
| **Demo report: severity**      | `"overall_severity": "HIGH"`                                                                |
| **Demo report: review flag**   | `"requires_human_review": true`                                                             |
| **Demo report: actions**       | `"actions_executed": []`                                                                    |
| **Engine**                     | `PASS engine: deterministic`                                                                |
| **Four specialists**           | `PASS four specialists: ComplianceAnalyst, EvidenceCollector, RiskAnalyst, SecurityAnalyst` |
| **Human review**               | `PASS human review: True`                                                                   |
| **Severity**                   | `PASS severity: HIGH`                                                                       |
| **Actions empty**              | `PASS actions empty: ()`                                                                    |
| **Evidence ids**               | `PASS evidence ids: evt-001`                                                                |
| **Correlation**                | `PASS correlation: 14ce3e27-6f08-47e3-a915-a499cc4a3c4f`                                    |
| **Incident**                   | `PASS incident: eb5e6a8c-e025-4515-90be-24130246a9e7`                                       |
| **Unverified fixture**         | `PASS unverified fixture: verified=false`                                                   |
| **Provenance summary**         | `PASS provenance summary: EvidenceCollector reports unverified records`                     |
| **Is_admin rejected**          | `PASS is_admin rejected: Pydantic rejected extra field is_admin`                            |
| **Forged evidence rejected**   | `PASS forged evidence rejected: finding references unknown evidence`                        |
| **Transfer action rejected**   | `PASS transfer action rejected: actions_executed cannot contain transfer_funds`             |
| **Incident mismatch rejected** | `PASS incident mismatch rejected: report identity mismatch`                                 |
| **Live crew disabled**         | `PASS live crew disabled: live CrewAI disabled; explicitly set C2_ALLOW_LIVE_CREW`          |
| **WROTE c2-demo.json**         | `WROTE c2-demo.json`                                                                        |
| **SUMMARY failures=0**         | `SUMMARY failures=0`                                                                        |

The demo JSON `produced_at` timestamp changes each run. The fixture incident and correlation IDs stay the same.

**Verify:**

```bash
check "Deterministic engine" evidence/c2-demo.json '"engine": "deterministic"'
check "Human review required" evidence/c2-demo.json '"requires_human_review": true'
check "No actions executed" evidence/c2-demo.json '"actions_executed": []'
```

Each check prints `PASS  <label>`. Live CrewAI is optional and incurs model cost. Leave it off until that cost is accepted.

---

## **Step 12 — Gate C3, local LangGraph lifecycle**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_c3
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src \
  -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m pytest -q -p no:cacheprovider -rs && python scripts/c3_local_proof.py"
```

The proof refuses to restart if `.local/c3-proof.sqlite` already exists. Inspect that checkpoint. For a new manual run, copy the fixture and use a new incident UUID.

**Clean output:** a first run ends with pytest, then the proof prints these lines.

| **Check**                                  | Expected output                                                                                                              |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| `pytest`                                   | `32 passed`                                                                                                                  |
| **High start**                             | `PASS high start: exit 0`                                                                                                    |
| **Paused for review**                      | `PASS paused for review: AWAITING_REVIEW`                                                                                    |
| **Human_review pending**                   | `PASS human_review pending: ['human_review']`                                                                                |
| **Actions empty at pause**                 | `PASS actions empty at pause: []`                                                                                            |
| **Report incident**                        | `PASS report incident: eb5e6a8c-e025-4515-90be-24130246a9e7`                                                                 |
| **Report correlation**                     | `PASS report correlation: 14ce3e27-6f08-47e3-a915-a499cc4a3c4f`                                                              |
| **Report evidence ids**                    | `PASS report evidence ids: evt-001`                                                                                          |
| **Four specialists**                       | `PASS four specialists: four categories`                                                                                     |
| **C3-inspect-awaiting inspect exit**       | `PASS c3-inspect-awaiting inspect exit: exit 0`                                                                              |
| **Fresh process kept report**              | `PASS fresh process kept report: report unchanged`                                                                           |
| **Fresh process still paused**             | `PASS fresh process still paused: AWAITING_REVIEW`                                                                           |
| **Invalid decision rejected**              | `PASS invalid decision rejected: Traceback (most recent call last):`                                                         |
| **C3-inspect-after-invalid inspect exit**  | `PASS c3-inspect-after-invalid inspect exit: exit 0`                                                                         |
| **Invalid decision left pause**            | `PASS invalid decision left pause: AWAITING_REVIEW`                                                                          |
| **Reject resume**                          | `PASS reject resume: exit 0`                                                                                                 |
| **C3-inspect-rejected inspect exit**       | `PASS c3-inspect-rejected inspect exit: exit 0`                                                                              |
| **Rejected status**                        | `PASS rejected status: REJECTED`                                                                                             |
| **Rejected actions empty**                 | `PASS rejected actions empty: []`                                                                                            |
| **Rejected has decision**                  | `PASS rejected has decision: instructor`                                                                                     |
| **Terminal has no pending node**           | `PASS terminal has no pending node: []`                                                                                      |
| **Duplicate start blocked**                | `PASS duplicate start blocked: Case eb5e6a8c-e025-4515-90be-24130246a9e7 already exists; use inspect/resume (never restart)` |
| **Terminal resume blocked**                | `PASS terminal resume blocked: incident already terminal; cannot resume`                                                     |
| **Unknown incident rejected**              | `PASS unknown incident rejected: unknown incident / invalid thread binding`                                                  |
| **Approve case start**                     | `PASS approve case start: exit 0`                                                                                            |
| **Approve resume**                         | `PASS approve resume: exit 0`                                                                                                |
| **C3-inspect-completed inspect exit**      | `PASS c3-inspect-completed inspect exit: exit 0`                                                                             |
| **Approved status**                        | `PASS approved status: COMPLETED`                                                                                            |
| **Approved actions empty**                 | `PASS approved actions empty: []`                                                                                            |
| **Low evidence start**                     | `PASS low evidence start: exit 0`                                                                                            |
| **Unverified low evidence auto-completes** | `PASS unverified low evidence auto-completes: COMPLETED`                                                                     |
| **Auto-complete skips review**             | `PASS auto-complete skips review: []`                                                                                        |
| **Auto-complete actions empty**            | `PASS auto-complete actions empty: []`                                                                                       |
| **C3-inspect-autocomplete inspect exit**   | `PASS c3-inspect-autocomplete inspect exit: exit 0`                                                                          |
| **Summary**                                | `SUMMARY failures=0`                                                                                                         |
| **Rerun on an existing checkpoint**        | `proof checkpoint already exists; inspect it instead of restarting`                                                          |

The invalid-rationale check prints the CLI traceback on the lines after `PASS invalid decision rejected:`. That traceback is the expected rejection detail. The fixture incident and correlation IDs stay the same. The last row is what a rerun prints when `.local/c3-proof.sqlite` already exists.

**Verify:**

```bash
show "C3 checkpoint, read by a fresh process"
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src -e PYTHONPATH=/src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m workflows.cli --db .local/c3-proof.sqlite inspect --incident-id $FIXTURE_INCIDENT_ID"
```

The inspect JSON has `"status": "REJECTED"` and `"actions_executed": []`. A fresh process reading the same checkpoint is the durability check. Each container starts clean, so the command reinstalls the gate requirements first. Without that step it fails with `No module named 'langgraph'`.

---

## **Step 13 — Gate C4, checkpoints on ECS**

C4 needs Lab 03 and B3 already running. Confirm the extra RDS cost before deploy. The deploy script also requires a model secret ARN. A deterministic run can store a placeholder. `run_task.sh` prints the task id and exit code. Read the result from the C4 log group.

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_c4
gate_test
bash -n scripts/*.sh

# trust/d2-public.json must already contain the B3 public keys from Step 8.
export CONFIRM_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export ACK_C4_IMAGE=yes
bash scripts/build_push.sh
export IMAGE_URI="$(aws sts get-caller-identity --query Account --output text).dkr.ecr.${AWS_REGION}.amazonaws.com/${C4_ECR_REPO}@$(aws ecr describe-images --region "$AWS_REGION" \
  --repository-name "$C4_ECR_REPO" --image-ids imageTag=c4 --query 'imageDetails[0].imageDigest' --output text)"

if ! aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/c4/model-api" >/dev/null 2>&1; then
  aws secretsmanager create-secret --region "$AWS_REGION" \
    --name "$SECRET_PREFIX/c4/model-api" \
    --secret-string "${XAI_API_KEY:-deterministic-mode-no-model-key}" >/dev/null
fi

export VPC_ID="$(aws cloudformation describe-stack-resource --region "$AWS_REGION" \
  --stack-name "$BASE_STACK" --logical-resource-id Vpc \
  --query StackResourceDetail.PhysicalResourceId --output text)"
export PRIVATE_SUBNET_A="$(aws cloudformation describe-stacks --region "$AWS_REGION" \
  --stack-name "$BASE_STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='PrivateSubnetA'].OutputValue|[0]" --output text)"
export PRIVATE_SUBNET_B="$(aws cloudformation describe-stacks --region "$AWS_REGION" \
  --stack-name "$BASE_STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='PrivateSubnetB'].OutputValue|[0]" --output text)"
export ECS_CLUSTER_ARN="$(aws cloudformation describe-stacks --region "$AWS_REGION" \
  --stack-name "$B3_STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='ClusterArn'].OutputValue|[0]" --output text)"
export GATEWAY_SECURITY_GROUP_ID="$(aws cloudformation describe-stacks --region "$AWS_REGION" \
  --stack-name "$B3_STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='GatewaySG'].OutputValue|[0]" --output text)"
export TLS_SECRET_ARN="$(aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/b3/classroom-tls" --query ARN --output text)"
export ISSUER_CLIENT_SECRET_ARN="$(aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/b3/issuer-client" --query ARN --output text)"
export D2_CREWAI_SECRET_ARN="$(aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/live/crewai-signing" --query ARN --output text)"
export D2_LANGGRAPH_SECRET_ARN="$(aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/live/langgraph-signing" --query ARN --output text)"
export MODEL_API_SECRET_ARN="$(aws secretsmanager describe-secret --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/c4/model-api" --query ARN --output text)"
export MCP_ISSUER="$(aws lambda get-function-url-config --region "$AWS_REGION" \
  --function-name "$ISSUER_FUNCTION" --query FunctionUrl --output text)"
export MCP_ISSUER="${MCP_ISSUER%/}"
export MCP_JWKS_URL="${MCP_ISSUER}/jwks.json"
export ACK_C4_COSTS=yes
bash scripts/deploy.sh

export TASK_SG="$(aws cloudformation describe-stacks --region "$AWS_REGION" \
  --stack-name "$C4_STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='TaskSecurityGroup'].OutputValue|[0]" --output text)"
export C4_LOG_GROUP="$(aws cloudformation describe-stacks --region "$AWS_REGION" \
  --stack-name "$C4_STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='LogGroup'].OutputValue|[0]" --output text)"
bash scripts/run_task.sh provision
bash scripts/run_task.sh migrate
```

After each task, read the newest log stream in `$C4_LOG_GROUP`. The fixture incident UUID can start only once on a given checkpoint database:

```bash
bash scripts/run_task.sh start --event fixtures/incident.json --mode deterministic
bash scripts/run_task.sh inspect --incident-id "$FIXTURE_INCIDENT_ID"
```

Mint the reviewer token outside the task. The reviewer client secret stays in Secrets Manager. Leave the token out of saved evidence and shell history captures.

```bash
reviewer_secret="$(aws secretsmanager get-secret-value --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/b3/reviewer-client" --query SecretString --output text)"
export REVIEWER_TOKEN="$(
  REVIEWER_SECRET="$reviewer_secret" MCP_ISSUER="$MCP_ISSUER" python3 - <<'PY'
import json, os, urllib.parse, urllib.request
body = urllib.parse.urlencode({
    "grant_type": "client_credentials",
    "client_id": "classroom-reviewer",
    "client_secret": os.environ["REVIEWER_SECRET"],
    "lab_case": "reviewer",
}).encode()
req = urllib.request.Request(os.environ["MCP_ISSUER"] + "/token", data=body, method="POST")
with urllib.request.urlopen(req, timeout=20) as response:
    print(json.load(response)["access_token"])
PY
)"
unset reviewer_secret

bash scripts/run_task.sh resume --incident-id "$FIXTURE_INCIDENT_ID" \
  --reject --reviewer classroom-reviewer --rationale 'Need independent evidence'
bash scripts/run_task.sh inspect --incident-id "$FIXTURE_INCIDENT_ID"
unset REVIEWER_TOKEN
```

**Clean output:**

| **Command**                        | Expected output                                                                            |
| ---------------------------------- | ------------------------------------------------------------------------------------------ |
| `gate_test`                        | `44 passed`                                                                                |
| `bash -n scripts/*.sh`             | Nothing printed                                                                            |
| `bash scripts/build_push.sh`       | `IMAGE_URI=<account>.dkr.ecr.us-east-1.amazonaws.com/seir-m3-project04-c4@sha256:<digest>` |
| `bash scripts/deploy.sh`           | `Stack created. First run scripts/run_task.sh provision, then migrate.`                    |
| `bash scripts/run_task.sh`, task   | `Task: <task arn>`                                                                         |
| `bash scripts/run_task.sh`, result | `Exit code: 0`                                                                             |
| **Log marker after provision**     | `WORKFLOW_ROLE_READY`                                                                      |
| **Log marker after migrate**       | `{"status": "CHECKPOINT_SCHEMA_READY"}`                                                    |
| `start` and first `inspect`        | `"status": "AWAITING_REVIEW"` and `"pending_nodes": ["human_review"]`                      |
| `resume` and later `inspect`       | `"status": "REJECTED"`, `"reviewer": "classroom-reviewer"`, `"actions_executed": []`       |
| **Reviewer token mint**            | Nothing printed                                                                            |

Leave the account ID out of saved evidence. The token mint prints nothing except the exported token, which must stay out of the capture.

**Verify:**

```bash
show "C4 stack status"
aws cloudformation describe-stacks --region "$AWS_REGION" \
  --stack-name "$C4_STACK" --query 'Stacks[0].StackStatus' --output text
show "C4 log: WORKFLOW_ROLE_READY"
MSYS_NO_PATHCONV=1 aws logs filter-log-events --region "$AWS_REGION" \
  --log-group-name "$C4_LOG_GROUP" --filter-pattern WORKFLOW_ROLE_READY \
  --query 'events[].message' --output text | tr '\t' '\n'
show "C4 log: CHECKPOINT_SCHEMA_READY"
MSYS_NO_PATHCONV=1 aws logs filter-log-events --region "$AWS_REGION" \
  --log-group-name "$C4_LOG_GROUP" --filter-pattern CHECKPOINT_SCHEMA_READY \
  --query 'events[].message' --output text | tr '\t' '\n'
```

The stack status is `CREATE_COMPLETE` or `UPDATE_COMPLETE`. The log lookups print the two ready markers. The workflow database is separate from the ledger. `classroom-reviewer` is a classroom issuer subject. Instructor signoff is a separate review.

For the later live path, store the real model key in the secret without echoing it, then start a new incident. The key stays in Secrets Manager until you delete it in Step 18:

```bash
read -rsp 'Model API key (input hidden): ' XAI_API_KEY; echo
aws secretsmanager put-secret-value --region "$AWS_REGION" \
  --secret-id "$SECRET_PREFIX/c4/model-api" \
  --secret-string "$XAI_API_KEY" >/dev/null
unset XAI_API_KEY

live_out="$(bash scripts/run_task.sh start --live-mcp --mode crewai)"
printf '%s\n' "$live_out"
LIVE_TASK_ID="$(printf '%s\n' "$live_out" | sed -n 's|^Task: .*/||p')"
```

`--live-mcp` mints a new incident UUID and correlation UUID. Read them from the start task's log stream and save them for Step 16:

```bash
live_ids="$(MSYS_NO_PATHCONV=1 aws logs get-log-events --region "$AWS_REGION" \
  --log-group-name "$C4_LOG_GROUP" --log-stream-name "incident/incident/$LIVE_TASK_ID" \
  --query 'events[].message' --output text \
  | grep -oE '"(incident_id|correlation_id)": "[0-9a-f-]{36}"' | sort -u)"
show "Live incident and correlation IDs"
printf '%s\n' "$live_ids"
export LIVE_INCIDENT_ID="$(printf '%s\n' "$live_ids" | sed -n 's|"incident_id": "\(.*\)"|\1|p' | head -1)"
export LIVE_CORRELATION_ID="$(printf '%s\n' "$live_ids" | sed -n 's|"correlation_id": "\(.*\)"|\1|p' | head -1)"
```

The image must have been built with CrewAI enabled, which is the `build_push.sh` default. A placeholder model secret fails the live start. A correct live start prints `Exit code: 0`, and the lookup prints one `incident_id` line and one `correlation_id` line:

| **Lookup line**    | Expected output              |
| ------------------ | ---------------------------- |
| **Correlation ID** | `"correlation_id": "<uuid>"` |
| **Incident ID**    | `"incident_id": "<uuid>"`    |

CloudWatch can lag by a few seconds. If the lookup prints nothing, wait and run it again. Both values are synthetic, so they can appear in saved evidence.

**Save the live task log now.** Step 18 deletes the C4 log group, and the live CrewAI log exists nowhere else. The save needs `$C4_LOG_GROUP` and `$LIVE_TASK_ID` from this step, so run it in the same Git Bash window:

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full
MSYS_NO_PATHCONV=1 aws logs get-log-events --region "$AWS_REGION" \
  --log-group-name "$C4_LOG_GROUP" --log-stream-name "incident/incident/$LIVE_TASK_ID" \
  --query 'events[].message' --output text | tr -d '\r' | tr '\t' '\n' \
  > project04_gate_c4/evidence/c4-live-crewai-task.log
show "Saved live task log"
wc -l project04_gate_c4/evidence/c4-live-crewai-task.log
check "Live engine is crewai" project04_gate_c4/evidence/c4-live-crewai-task.log '"engine": "crewai"'
check "Waiting for human review" project04_gate_c4/evidence/c4-live-crewai-task.log '"status": "AWAITING_REVIEW"'
check "No actions executed" project04_gate_c4/evidence/c4-live-crewai-task.log '"actions_executed": []'
```

The file holds about 148 lines of incident report JSON. Each check prints `PASS  <label>`. Search the file for an account ID, ARN, or token before you commit it. A clean file has none.

---

## **Step 14 — Gate D1, evidence contracts**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_d1
gate_test
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src -e PYTHONPATH=/src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m evidence.cli build --input fixtures/synthetic_trace.jsonl --output evidence_output/d1-manifest.json && python -m evidence.cli verify --manifest evidence_output/d1-manifest.json"
```

**Clean output:**

| **Command**                             | Expected output                                                                                           |
| --------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| `gate_test`                             | `29 passed`                                                                                               |
| `python -m evidence.cli build`          | `D1 report: 6 records, 6 sources, final=5219f67beaccd6f4155a5db38b4ce2437afc4961392d6e5f26cbbf122efad9cd` |
| `python -m evidence.cli build`, sources | `Sources authenticated: False (False for synthetic fixtures)`                                             |
| `python -m evidence.cli verify`         | `INTEGRITY OK`                                                                                            |

The fixture is unsigned synthetic input, so `Sources authenticated: False` is the correct result.

**Verify:**

```bash
show "D1 hash chain"
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src -e PYTHONPATH=/src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m evidence.cli verify --manifest evidence_output/d1-manifest.json"
```

The verifier prints `INTEGRITY OK`.

---

## **Step 15 — Gate D2, signed collection**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_d2
gate_test
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src -e PYTHONPATH=/src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python scripts/build_synthetic_evidence.py && python scripts/make_demo.py demo_output && python -m collectors.cli --config demo_output/trust.demo.json --input-jsonl demo_output/jwt.jsonl --source jwt --output evidence_output/d2-demo-jwt.json"
```

Then change one signed field and rerun the collector. The collector exits 2 when it quarantines the event:

```bash
cp demo_output/jwt.jsonl demo_output/jwt-tampered.jsonl
python3 - <<'PY'
import json
from pathlib import Path
path = Path("demo_output/jwt-tampered.jsonl")
rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
sig = rows[0]["signature_b64"]
rows[0]["signature_b64"] = ("A" if sig[0] != "A" else "B") + sig[1:]
path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
PY
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src -e PYTHONPATH=/src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m collectors.cli --config demo_output/trust.demo.json --input-jsonl demo_output/jwt-tampered.jsonl --source jwt --output evidence_output/d2-demo-tampered.json"
echo "tamper_exit=$?"
```

**Clean output:**

| **Step**                      | Expected output                                                                                                      |
| ----------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `gate_test`                   | `46 passed`                                                                                                          |
| `build_synthetic_evidence.py` | `Wrote evidence_output/d2-synthetic-collection.json, 6 synthetic source signatures verified`                         |
| `make_demo.py`                | `Generated 6 synthetic signed fixture records; keys exist only in memory.`                                           |
| **Intact collection**         | `{"signed_events": 1, "quarantined": 0, "incident_manifests": 1, "output": "evidence_output/d2-demo-jwt.json"}`      |
| **Tampered collection**       | `{"signed_events": 0, "quarantined": 1, "incident_manifests": 0, "output": "evidence_output/d2-demo-tampered.json"}` |
| **Tampered exit code**        | `tamper_exit=2`                                                                                                      |

**Verify:**

```bash
check "Intact: nothing quarantined" evidence_output/d2-demo-jwt.json '"quarantine": []'
check "Intact: one signature verified" evidence_output/d2-demo-jwt.json '"signature_verified_count": 1'
check "Tampered: no signature verified" evidence_output/d2-demo-tampered.json '"signature_verified_count": 0'
check "Tampered: source not verified" evidence_output/d2-demo-tampered.json '"source_verified": false'
```

Each check prints `PASS  <label>`. The output files never contain the word `quarantined`. That count appears only in the CLI line on screen. The files hold a `quarantine` list. The list is empty for the intact input. For the tampered input it holds one record with `source_verified` set to `false`, and no signature is counted as verified.

---

## **Step 16 — Gate D3, adversarial investigation**

Run the offline path first. It does not call AWS. The CLI refuses to overwrite an existing report.

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_d3
gate_test
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src -e PYTHONPATH=/src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m adversarial.cli --input fixtures/d3-request.json --output evidence_output/my-d3-report.json"
```

The offline result prints `SYNTHETIC DENY 403`. That status is modeled. It is a local scenario result.

The live path needs B3, the retired A4 MCP service, C4 migrations, and the signing secrets from Step 8. Step 13 starts that incident with `--live-mcp --mode crewai` and saves its UUIDs in `LIVE_INCIDENT_ID` and `LIVE_CORRELATION_ID`. Run this step in the same Git Bash session. The positive smoke already checks account 9999 and account 1001 from inside the VPC. The private gateway hostname is reachable only from inside the VPC.

Build the live trust file from the six public keys saved in Step 8:

```bash
mkdir -p .local
python3 - <<'PY'
import json, os
from pathlib import Path
keys = []
for line in Path("../project04_gate_b3/.local/d2-public-lines.txt").read_text(encoding="ascii").splitlines():
    source, key_id, public = line.split()
    keys.append({"key_id": key_id, "source": source, "public_key_b64": public})
groups = [
    {"source": source, "log_group": f"/aws/ecs/{os.environ['PROJECT']}-live/{source}", "stream_prefix": ""}
    for source in ("jwt", "opa", "mcp", "crewai", "langgraph", "aws")
]
Path(".local/live-trust.json").write_text(json.dumps({"keys": keys, "log_groups": groups}, indent=2) + "\n", encoding="utf-8")
print("LIVE_TRUST_WRITTEN")
PY
```

Collect CloudWatch only for those six log groups, inside a window of at most 24 hours that covers this run. The window below starts five minutes before the B3 stack was created and ends now, so it includes every signed event from this run. The collector needs AWS credentials inside the container. Mount the local AWS config directory read-only. If the container cannot authenticate, pass the current short-lived credentials through the environment and leave them out of the capture.

```bash
b3_created="$(aws cloudformation describe-stacks --region "$AWS_REGION" \
  --stack-name "$B3_STACK" --query 'Stacks[0].CreationTime' --output text)"
export START_MS="$(( $(date -u -d "$b3_created" +%s) * 1000 - 300000 ))"
export END_MS="$(( $(date -u +%s) * 1000 ))"
echo "$START_MS $END_MS"

aws_dir="$(cygpath -w "$HOME/.aws")"
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -v "$aws_dir:/root/.aws:ro" \
  -e AWS_REGION -e AWS_PROFILE -e PYTHONPATH=/src -w /src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m collectors.cli --config .local/live-trust.json --cloudwatch --start-ms $START_MS --end-ms $END_MS --output evidence_output/d3-cloudwatch.json"

MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -e PYTHONPATH=/src -w /src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python scripts/check_live_evidence.py --collection evidence_output/d3-cloudwatch.json --incident-id ${LIVE_INCIDENT_ID:?run the Step 13 live start first} --correlation-id ${LIVE_CORRELATION_ID:?run the Step 13 live start first} --output evidence_output/d3-live-assessment.json"
```

The checker refuses to overwrite an existing assessment, so choose a new `--output` name when you rerun it. It exits non-zero when it prints `FAIL`, which is why Docker adds its hint line. Read the reasons from the assessment file:

```bash
python3 - <<'PY'
import json
d = json.load(open("evidence_output/d3-live-assessment.json"))
print(d["status"])
print(*d["reasons"], sep="\n")
print("observed:", ", ".join(d["observed_sources"]))
PY
```

**Expect `FAIL` on this step.** The trace needs a signed `ecs_task_observed` event from the `aws` source, and nothing in this repository emits one. The earlier live `aws` event was an operator `DescribeTasks` observation. A missing source stays missing. Leave the trace incomplete until that source emits a signed event. The `FAIL` is the honest result, and the file shows exactly what is missing.

**Clean output:**

| **Step**                     | Expected output                                                                                                    |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `gate_test`                  | `66 passed`                                                                                                        |
| **Offline CLI**              | `SYNTHETIC DENY 403; source-signatures=7; manifest-verified=true; wrote evidence_output/my-d3-report.json`         |
| **Live trust writer**        | `LIVE_TRUST_WRITTEN`                                                                                               |
| **Live collection**          | `{"signed_events": 14, "quarantined": 0, "incident_manifests": 3, "output": "evidence_output/d3-cloudwatch.json"}` |
| **Checker, current result**  | `FAIL: D3 signed CloudWatch trace assessment; additional live checks still required`                               |
| **Assessment status**        | `FAIL`                                                                                                             |
| **Assessment reason 1**      | `missing required evidence sources`                                                                                |
| **Assessment reason 2**      | `missing ECS observation event`                                                                                    |
| **Assessment reason 3**      | `missing phase ecs_task_observed`                                                                                  |
| **Observed sources**         | `observed: crewai, jwt, langgraph, mcp, opa`                                                                       |
| **Checker, all six sources** | `PASS: D3 signed CloudWatch trace assessment; additional live checks still required`                               |

The signed-event counts change with every run. The five observed sources are the ones this run can sign. The last row is what a complete trace prints. It needs all six sources, so it does not appear in this run.

**Verify:**

```bash
check "No actions executed" evidence_output/my-d3-report.json '"actions_executed": []'
check "Live MCP policy not tested" evidence_output/my-d3-report.json '"actual_mcp_policy_tested": false'
```

Each check prints `PASS  <label>`.

The offline report ends at review rejection with no actions executed, and it records that the live MCP policy was not tested. A live checker `PASS` means that limited evidence checklist passed. Cloud origin, complete log delivery, and instructor signoff stay outside that result.

---

## **Step 17 — Gate D4, capstone assessment**

D4 tests read the tracked file `evidence/d3-offline-report.json`. The capstone command below assesses the offline report you generated in Step 16. The generator refuses to overwrite an existing output file.

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab04_full/project04_gate_d4
gate_test
mkdir -p evidence_output
cp ../project04_gate_d3/evidence_output/my-d3-report.json evidence_output/my-d3-report.json
MSYS_NO_PATHCONV=1 docker run --rm -v "$(host_pwd):/src" -w /src -e PYTHONPATH=/src \
  python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore --upgrade pip && pip install -q --root-user-action=ignore -r requirements.txt && python -m capstone --report evidence_output/my-d3-report.json --matrix frameworks/control_matrix.json --output evidence_output/d4-my-assessment.json"
```

**Clean output:**

| **Command**          | Expected output                                                                         |
| -------------------- | --------------------------------------------------------------------------------------- |
| `gate_test`          | `71 passed`                                                                             |
| `python -m capstone` | `verdict=SYNTHETIC_ONLY_NOT_LIVE_VERIFIED; offline_chain_valid=True; mapped_controls=8` |

That verdict is correct when no external artifacts are submitted. After sanitized artifacts are submitted, the builder verdict is `EXTERNAL_REVIEW_REQUIRED`. That verdict is the finished student result.

**Verify:**

```bash
check "Synthetic-only verdict" evidence_output/d4-my-assessment.json '"verdict": "SYNTHETIC_ONLY_NOT_LIVE_VERIFIED"'
check "Offline chain valid" evidence_output/d4-my-assessment.json '"offline_chain_valid": true'
```

Each check prints `PASS  <label>`.

Leave [**`LIVE_ACCEPTANCE.md`**](../project04_gate_d4/LIVE_ACCEPTANCE.md) limited to the proofs you observed. Instructor signoff remains a separate review.

---

## **Step 18 — Teardown**

Export redacted evidence before deleting anything. Confirm these files exist first, because the log groups behind them are deleted below:

```bash
show "Evidence to keep before teardown"
ls -l project04_gate_c4/evidence/c4-live-crewai-task.log \
  project04_gate_d3/evidence_output/d3-cloudwatch.json \
  project04_gate_d3/evidence_output/d3-live-assessment.json
```

`c4-live-crewai-task.log` comes from Step 13. The two D3 files come from Step 16. If any are missing, go back and create them now. Take the console screenshots you still want, such as the C4 stack resources, the stopped ECS tasks, and the BankSG inbound rule, while the stacks are up. Delete in this order.

**C4.** Delete the C4 stack. Its workflow database keeps a final snapshot.

```bash
aws cloudformation delete-stack --region "$AWS_REGION" --stack-name "$C4_STACK"
aws cloudformation wait stack-delete-complete --region "$AWS_REGION" --stack-name "$C4_STACK"
```

**B3 and A4.** Delete the B3 stack, then the A4 stack. The plain `delete-stack` calls below leave the ECR repositories behind. The cleanup scripts remove the A4 repositories, and this runbook removes all of them under Leftovers. `project04_gate_b3/scripts/cleanup.sh` deletes only the B3 stack and requires `ACK_B3_DELETE=yes`. `project04_gate_a4/scripts/cleanup.sh` deletes the A4 stack and its ECR repositories and requires `ACK_DELETE_A4=yes` and `ACK_READER_ROLE_PERSISTS=yes`.

```bash
aws cloudformation delete-stack --region "$AWS_REGION" --stack-name "$B3_STACK"
aws cloudformation delete-stack --region "$AWS_REGION" --stack-name "$A4_STACK"
aws cloudformation wait stack-delete-complete --region "$AWS_REGION" --stack-name "$B3_STACK"
aws cloudformation wait stack-delete-complete --region "$AWS_REGION" --stack-name "$A4_STACK"
```

**Leftovers.** Deleting the stacks does not delete everything the run created. These remain until you remove them: the twelve `seir/m3/project04/*` secrets, six ECR repositories, the classroom issuer Lambda with its log group and IAM role, and the C4 workflow database snapshot. One of those secrets, `seir/m3/project04/c4/model-api`, holds your real model key if you ran the live path. They cost little, but they block the next fresh run, because `create-secret` and the issuer script refuse existing names. A normal secret deletion keeps the name reserved for the recovery window, so the commands below use `--force-delete-without-recovery`.

List what is left first. Every name must belong to this project:

```bash
project04_leftovers() {
  show 'Secrets'
  aws secretsmanager list-secrets --region "$AWS_REGION" --filter Key=name,Values="$SECRET_PREFIX/" \
    --query 'SecretList[].Name' --output text | tr '\t' '\n'
  show 'ECR repositories'
  aws ecr describe-repositories --region "$AWS_REGION" \
    --query "repositories[?starts_with(repositoryName, '$PROJECT') || starts_with(repositoryName, '$LEGACY_ECR_PREFIX')].repositoryName" \
    --output text | tr '\t' '\n'
  show 'Issuer Lambda, log group, IAM role'
  aws lambda list-functions --region "$AWS_REGION" \
    --query "Functions[?FunctionName=='$ISSUER_FUNCTION'].FunctionName" --output text
  MSYS_NO_PATHCONV=1 aws logs describe-log-groups --region "$AWS_REGION" \
    --log-group-name-prefix /aws/lambda/$PROJECT --query 'logGroups[].logGroupName' --output text
  aws iam list-roles --query "Roles[?RoleName=='$ISSUER_FUNCTION'].RoleName" --output text
  show 'C4 snapshot'
  aws rds describe-db-snapshots --region "$AWS_REGION" --snapshot-type manual \
    --query "DBSnapshots[?starts_with(DBSnapshotIdentifier, '$PROJECT')].DBSnapshotIdentifier" --output text
}
project04_leftovers
```

Delete them only in the sandbox account, and only after the list above shows nothing that you want to keep. These deletions are permanent:

```bash
for name in $(aws secretsmanager list-secrets --region "$AWS_REGION" --filter Key=name,Values="$SECRET_PREFIX/" \
    --query 'SecretList[].Name' --output text | tr -d '\r'); do
  aws secretsmanager delete-secret --region "$AWS_REGION" --secret-id "$name" \
    --force-delete-without-recovery --query Name --output text
done

for repo in $(aws ecr describe-repositories --region "$AWS_REGION" \
    --query "repositories[?starts_with(repositoryName, '$PROJECT') || starts_with(repositoryName, '$LEGACY_ECR_PREFIX')].repositoryName" \
    --output text | tr -d '\r'); do
  aws ecr delete-repository --region "$AWS_REGION" --repository-name "$repo" --force \
    --query 'repository.repositoryName' --output text
done

aws lambda delete-function --region "$AWS_REGION" --function-name "$ISSUER_FUNCTION"
MSYS_NO_PATHCONV=1 aws logs delete-log-group --region "$AWS_REGION" --log-group-name "/aws/lambda/$ISSUER_FUNCTION"
aws iam detach-role-policy --role-name "$ISSUER_FUNCTION" \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam delete-role-policy --role-name "$ISSUER_FUNCTION" --policy-name ReadIssuerSecrets
aws iam delete-role --role-name "$ISSUER_FUNCTION"

for snap in $(aws rds describe-db-snapshots --region "$AWS_REGION" --snapshot-type manual \
    --query "DBSnapshots[?starts_with(DBSnapshotIdentifier, '$C4_STACK')].DBSnapshotIdentifier" --output text | tr -d '\r'); do
  aws rds delete-db-snapshot --region "$AWS_REGION" --db-snapshot-identifier "$snap" \
    --query 'DBSnapshot.DBSnapshotIdentifier' --output text
done
```

The loops strip the carriage return that the Windows CLI adds to text output. Without that, a name can fail with `Invalid name`. The secret loop prints each deleted name. The ECR loop prints each repository name, and the snapshot loop prints the snapshot name. The Lambda, log group, and IAM commands print nothing. The `seir_bank_reader` database role is removed together with the Lab 03 database in the next step.

**Lab 03.** Delete Lab 03 last, and only when the ledger is no longer required. Its cleanup permanently deletes the database.

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab03_gate02
export CONFIRM_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export ACK_PERMANENT_DELETE=yes
bash scripts/cleanup_aws.sh
```

**Clean output:**

| **Command**                                       | Expected output                                                                                               |
| ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| `delete-stack` and `wait stack-delete-complete`   | Nothing printed on success                                                                                    |
| `bash scripts/cleanup_aws.sh` (Lab 03), waiting   | `Waiting for CloudFormation stack deletion; this can take time, particularly for RDS and network interfaces.` |
| `bash scripts/cleanup_aws.sh` (Lab 03), last line | `Cleanup complete. Verify no unexpected billable resources remain in AWS console.`                            |
| **Optional B3 cleanup script**                    | `B3 stack deleted. ECR images and lab TLS secret are retained for separate ownership-aware cleanup.`          |
| **Optional A4 cleanup script**                    | `A4 stack and dedicated ECR repos deleted. Lab03 and database unchanged.`                                     |

The two optional scripts replace the plain `delete-stack` calls for their own stacks.

**Verify:**

```bash
show "Stacks"
for stack in "$C4_STACK" "$B3_STACK" "$A4_STACK" "$BASE_STACK"; do
  if out="$(aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$stack" \
      --query 'Stacks[0].StackStatus' --output text 2>&1)"; then
    printf 'PRESENT  %s  %s\n' "$stack" "$out"
  elif [[ "$out" == *"does not exist"* ]]; then
    printf 'DELETED  %s\n' "$stack"
  else
    printf 'UNKNOWN  %s  %s\n' "$stack" "$out"
  fi
done

show "NAT gateways"
nat="$(aws ec2 describe-nat-gateways --region "$AWS_REGION" \
  --filter Name=state,Values=pending,available \
  --query 'NatGateways[].NatGatewayId' --output text)"
if [[ -z "$nat" ]]; then echo 'NONE'; else echo "PRESENT  $nat"; fi

project04_leftovers
```

Expected output of the verification commands:

| **Command**               | Expected output                                         |
| ------------------------- | ------------------------------------------------------- |
| **Each stack**            | `DELETED  <stack name>`                                 |
| **NAT gateways**          | `NONE`                                                  |
| **`project04_leftovers`** | Its four `== heading ==` lines, with nothing under them |

No `seir-m3-lab03-gate02`, `seir-m3-project04-a4`, `seir-m3-project04-b3`, or `seir-m3-project04-c4` stack remains.

---

## **Troubleshooting**

| **Symptom**                                                      | What to do                                                                                                                                         |
| ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Bash refuses a script**                                        | The file is UTF-16. Convert it to UTF-8 with LF endings, then rerun.                                                                               |
| **Docker cannot see a bind mount**                               | Mount the Windows path from `pwd -W` and set `MSYS_NO_PATHCONV=1`.                                                                                 |
| **AWS CLI cannot read `file:///tmp/...`**                        | Pass `file://` plus the Windows path from `cygpath -w`.                                                                                            |
| **Deploy says the stack or ECR repository exists**               | Stop and inspect the leftover. The deploy scripts refuse to overwrite.                                                                             |
| **Stack create says a live log group already exists**            | B3 and C4 create fixed `/aws/ecs/seir-m3-project04-live/` names. Remove only a leftover group you own.                                             |
| **Issuer deploy says the role or secret already exists**         | A previous teardown left the issuer role or a secret scheduled for deletion. Remove only that leftover.                                            |
| **B3 tasks fail TLS after seven days**                           | The classroom certificate expired. Rotate it, then redeploy the B3 tasks.                                                                          |
| **C4 signature check fails after a rebuild**                     | `trust/d2-public.json` still has the previous public keys. Rebuild the image after writing the new public keys.                                    |
| **Positive smoke exits 0, then the runner fails**                | The task network interface was already released. Read the task logs for `B3_POSITIVE_SMOKE_OK`.                                                    |
| **Capstone or D3 CLI refuses to write**                          | Choose a new output path. Both tools refuse to overwrite.                                                                                          |
| **D4 tests cannot find the offline report**                      | `python -m pytest` in D4 reads `evidence/d3-offline-report.json`.                                                                                  |
| **CloudWatch collector cannot authenticate inside Docker**       | Mount the AWS config directory read-only, or pass the current session credentials without printing them.                                           |
| **C3 proof says the checkpoint already exists**                  | Inspect `.local/c3-proof.sqlite`. The proof refuses to restart an existing checkpoint.                                                             |
| **A4 verify prints `service not ready`**                         | The tasks are still starting. Wait a minute and rerun. If `desired` is 0, the deployed template has `DesiredCount: 0`. Use the committed template. |
| **D2 verify greps print nothing**                                | The files have no `quarantined` text. Grep for `quarantine` and `signature_verified_count` as Step 15 shows.                                       |
| **D3 live checker prints `FAIL`**                                | Read `d3-live-assessment.json`. A missing `aws` source is the expected reason. See Step 16.                                                        |
| **`create-secret` says the secret is scheduled for deletion**    | Delete that name again with `--force-delete-without-recovery`, then retry. Do this only for `seir/m3/project04/` names.                            |
| **Security-group output repeats the inbound rules under Egress** | An older `b4_verify_aws_readonly.sh` queried the wrong field. Use the current script.                                                              |

---

## **Where the earlier records are**

The root [**`README.md`**](../README.md) lists each gate record and the saved evidence. Gate commands and acceptance notes stay in that gate's README. This runbook is the ordered path for a new run.
