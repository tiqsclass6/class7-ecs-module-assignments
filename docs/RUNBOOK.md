# **Lab 03 Gate 03 Runbook — Concurrency, failure injection and durable recovery (Windows / Git Bash)**

**Lab:** SEIR Foundations — Module 3, Lab 03, Gate 03
**Goal:** Prove the synthetic ledger stays correct under concurrent and duplicate requests, and that committed transfers survive a database interruption — locally (Compose) and, optionally, through an RDS reboot behind the Gate 02 ECS/ALB stack.
**AWS needed:** Parts A–C and E are local and free. Part D (optional, instructor-approved) redeploys the Gate 02 stack for about 25 minutes, roughly **$0.06**.
**Verified:** the full lab, including Part D, was run end to end on 2026-12-07 in Git Bash on Windows 11 with Docker Desktop. Example output and screenshots below are from that run (redacted); the completed report is [`../evidence/INCIDENT_REPORT.md`](../evidence/INCIDENT_REPORT.md). The lab scripts were run exactly as shown; the inline observation snippets in Steps 5 and 9 perform the same checks as that run, split into copy-paste steps.

> This lab **intentionally changes balances**. Use only your own disposable sandbox and local database.

---

## **What you are testing**

| **Signal**                | Question it answers                                | Expected during a DB outage             |
| ------------------------- | -------------------------------------------------- | --------------------------------------- |
| **`/health`**             | Is the FastAPI process up?                         | 200                                     |
| **`/ready`**              | Can the API run COBOL? (what the ALB checks)       | 200                                     |
| **`/db/ready`**           | Can the API reach PostgreSQL?                      | **503**                                 |
| **Transaction integrity** | Is every committed transfer complete and balanced? | Always holds — checked by the audit SQL |

---

## **Prerequisites — check these FIRST**

| **Need**                    | Check                                                                                    |
| --------------------------- | ---------------------------------------------------------------------------------------- |
| **Lab 03 Gates 01–02 done** | —                                                                                        |
| **Docker Desktop running**  | `docker info --format '{{.OSType}}'` → `linux`                                           |
| **Python 3 in Git Bash**    | `python3 --version` (the stress test uses only the standard library)                     |
| **Port 8080 free**          | `docker ps --format '{{.Names}} {{.Ports}}' \| grep 8080` → nothing                      |
| **For Part D only**         | AWS CLI signed in to your sandbox; no `seir-m3-lab03-gate02` stack or ECR repo left over |

> **Shared volume with Gate 01:** Gate 01 and Gate 03 both use the Compose project name `seir-m3-lab03`, so they share the volume `seir-m3-lab03_pgdata`. PostgreSQL only reads the password when the volume is **first created**. If the volume was created by the other gate with a different `.env` password, the API gets `password authentication failed` and `/db/ready` returns 503. Check with `docker volume ls --filter name=seir-m3-lab03`; if a volume exists from the other gate, either reuse that gate's password or (with instructor approval) delete it with `docker compose down -v`.

---

## **Step 0 — Open Git Bash in the gate folder**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab03_gate03
mkdir -p evidence
```

---

## **Step 1 — Local password file (`.env`)**

Generate a random local-only password (no need to open an editor):

```bash
[ -f .env ] || { umask 077; printf 'POSTGRES_PASSWORD=%s\n' "$(python3 -c 'import secrets; print(secrets.token_hex(24))')" > .env; }
grep -c CHANGE_THIS .env      # must print 0
grep -x '.env' .gitignore     # must print .env — never commit it
```

---

## **Step 2 — Part A: preflight (unit tests, start, verify)**

Run the tests in a container, so you don't need FastAPI and psycopg installed in Windows Python:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/src" -w /src -e PYTHONDONTWRITEBYTECODE=1 python:3.12-slim-bookworm \
  sh -c "pip install -q --no-cache-dir --root-user-action=ignore -r requirements-dev.txt && python -m unittest discover -s tests -v" 2>&1 | tail -3
```

**Success check:** `Ran 18 tests` and `OK`.

```bash
docker compose up --build -d
docker compose ps
bash scripts/verify.sh 2>&1 | tee evidence/A-preflight.txt
```

**Success check:** `db` is `(healthy)`, `api` is `Up`, and `PASS: COBOL interest, Postgres readiness, ...`.

`verify.sh` posts a $1.25 transfer. That is fine: the stress test only requires the **total** to be 150000 cents and each account to hold at least $25.

---

## **Step 3 — Part B: concurrency and idempotency**

```bash
python3 scripts/gate03_stress.py --base http://127.0.0.1:8080 --workers 8 --ack-synthetic 2>&1 | tee evidence/B-stress-and-audit.txt
bash scripts/gate03_audit_local.sh 2>&1 | tee -a evidence/B-stress-and-audit.txt
```

**Success check (verified run):**

```text
BASELINE {1001: 99875, 1002: 50125}
PASS concurrent unique operations: 20 accepted, balances returned to baseline
PASS idempotency: 1 posted + 11 replays, $1.25 transferred exactly once
PASS conflicting idempotency payload: HTTP 409, zero state change
PASS rejection rollback: same id subsequently accepted, no phantom transfer
FINAL {1001: 99850, 1002: 50150}
PASS Gate 03 API stress and conservation checks
```

and in the audit: the unbalanced-ledger query returns **`(0 rows)`**, `missing_ledger_transfers` is **0**, `total_balance_cents` is **150000**.

What each check proves:

| **Test**                                                          | Proves                                                                                                               |
| ----------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| **20 unique $1.00 transfers in opposite directions, 8 at a time** | Row locks (`FOR NO KEY UPDATE`, ascending account ID) serialize concurrent updates without deadlocks or lost updates |
| **12 simultaneous requests with one UUID**                        | The unique `transfer_id` makes retries safe: exactly one posting                                                     |
| **Same UUID, different amount → 409**                             | A key cannot be reused for a different transfer                                                                      |
| **Overdraft → 409, then same UUID with $1.00 → posted**           | The rejected attempt rolled back completely — not even the `transfers` row remained                                  |

If anything fails or the audit returns rows: **stop and keep the evidence** — do not reset the database first.

---

## **Step 4 — Part C: local database outage**

```bash
ACK_LOCAL_OUTAGE=yes bash scripts/gate03_outage_local.sh 2>&1 | tee evidence/C-local-outage.txt
```

**Success check:**

```text
PostgreSQL stopped (volume retained); expect HTTP 503 /db/ready.
During outage: /db/ready = 503, /health = 200
Postgres restored, /db/ready=200
```

and the account 1001 balance printed before and after is identical. The outage lasts only a few seconds (about 9 s in the verified run). If the script is interrupted, run `docker compose start db`.

---

## **Step 5 — Part C: controlled observation (for the incident report)**

The script is fast, so hold the database down yourself to see exactly what reads and writes do:

```bash
B=http://127.0.0.1:8080; J='Content-Type: application/json'
code() { curl --max-time 8 -s -o /dev/null -w '%{http_code}' "$B$1"; }
TID="$(python3 -c 'import uuid; print(uuid.uuid4())')"
BODY="{\"transfer_id\":\"$TID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"1.00\"}"
{
  docker compose stop db; echo "stopped at $(date -u +%H:%M:%SZ)"
  echo "/health=$(code /health) /ready=$(code /ready) /db/ready=$(code /db/ready)"
  echo "GET account: $(curl --max-time 8 -s -w ' [HTTP %{http_code}]' $B/v1/accounts/1001)"
  echo "POST transfer: $(curl --max-time 8 -s -w ' [HTTP %{http_code}]' $B/v1/transfers -H "$J" -d "$BODY")"
  echo "POST interest (COBOL): $(curl --max-time 8 -s -w ' [HTTP %{http_code}]' $B/v1/interest -H "$J" -d '{"principal":"1000.00","annual_rate_percent":"5.00","years":2}')"
  docker compose start db
  until [ "$(code /db/ready)" = 200 ]; do sleep 1; done; echo "/db/ready=200 at $(date -u +%H:%M:%SZ)"
  echo "Retry SAME id: $(curl -s -w ' [HTTP %{http_code}]' $B/v1/transfers -H "$J" -d "$BODY")"
  echo "Replay again: $(curl -s -w ' [HTTP %{http_code}]' $B/v1/transfers -H "$J" -d "$BODY")"
} 2>&1 | tee -a evidence/C-local-outage.txt
```

**Success check (verified run):**

| **Request while DB down**   | Result                                                          |
| --------------------------- | --------------------------------------------------------------- |
| **`/health`, `/ready`**     | 200, 200                                                        |
| **COBOL `/v1/interest`**    | 200                                                             |
| **`GET /v1/accounts/1001`** | 503 `database unavailable`                                      |
| **`POST /v1/transfers`**    | 503 `database unavailable`                                      |
| **Same ID after recovery**  | 200 **`replayed:false`** — the outage request committed nothing |
| **Replay again**            | 200 `replayed:true`                                             |

---

## **Step 6 — Part D (optional): deploy the Gate 02 stack from this folder**

Get instructor approval first. Billing starts here.

> This folder's `infra/gate02.yaml` pins PostgreSQL `16.16` (the original `16.10` was retired by RDS in us-east-1 and fails at deploy; the 2026-12-07 run in the incident report used `16.13`, and the template was moved to `16.16` on 2026-12-20). Confirm it is still offered — the result must be greater than 0:
>
> ```bash
> aws rds describe-orderable-db-instance-options --engine postgres --engine-version 16.16 \
>   --db-instance-class db.t3.micro --region us-east-1 --query 'length(OrderableDBInstanceOptions)'
> ```

```bash
export AWS_REGION=us-east-1 STACK_NAME=seir-m3-lab03-gate02 ECR_REPO=seir-m3-lab03-gate02
export ALLOWED_CIDR="$(curl -fsS https://checkip.amazonaws.com)/32"
aws sts get-caller-identity > evidence/00-identity.txt
export CONFIRM_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
echo "$CONFIRM_ACCOUNT_ID"            # must be your sandbox account
export GATE01_VALIDATED=yes ACK_COSTS=yes ACK_MIGRATE=yes
bash scripts/deploy.sh 2>&1 | grep -v ': Waiting$' | tee evidence/D1-deploy-and-migrate.txt
bash scripts/migrate.sh 2>&1 | tee -a evidence/D1-deploy-and-migrate.txt
```

**Success check:** `Successfully created/updated stack` (about 8 minutes in the verified run), then `Migration exit 0`.

Tip: you can run Steps 1–5 while the deploy is in progress.

---

## **Step 7 — Part D: AWS baseline**

```bash
bash scripts/verify_aws.sh 2>&1 | tee evidence/D2-aws-baseline.txt
```

**Success check:** ECS `2 / 2 / 0`, two `healthy` targets, and both `PASS` lines. Record the balances (verified run: 998.75 / 501.25, total 150000).

---

## **Step 8 — Part D: reboot RDS (Single-AZ, no failover)**

```bash
out() { aws cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$AWS_REGION" \
          --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text; }
export CONFIRM_DB_IDENTIFIER="$(out DatabaseId)"; echo "$CONFIRM_DB_IDENTIFIER"
echo "Reboot requested at $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee evidence/D3-rds-reboot.txt
ACK_RDS_REBOOT=yes bash scripts/gate03_rds_reboot.sh 2>&1 | tee -a evidence/D3-rds-reboot.txt
```

**Never** add `--force-failover` (the instance is Single-AZ) and never stop or delete RDS for this exercise.

---

## **Step 9 — Part D: observe the reboot**

Start this immediately after Step 8. It polls every few seconds and tries one transfer the first time `/db/ready` fails. Press **Ctrl+C** once RDS shows `available` and `/db/ready` has been 200 for several polls.

```bash
E="$(out Endpoint)"; TG="$(out TargetGroupArn)"; J='Content-Type: application/json'
code() { curl --max-time 6 -s -o /dev/null -w '%{http_code}' "$E$1"; }
TID="$(python3 -c 'import uuid; print(uuid.uuid4())')"
BODY="{\"transfer_id\":\"$TID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"1.00\"}"
T0=$(date +%s); wrote=0
while true; do
  S=$(aws rds describe-db-instances --db-instance-identifier "$CONFIRM_DB_IDENTIFIER" --region "$AWS_REGION" --query 'DBInstances[0].DBInstanceStatus' --output text)
  H=$(aws elbv2 describe-target-health --target-group-arn "$TG" --region "$AWS_REGION" --query 'length(TargetHealthDescriptions[?TargetHealth.State==`healthy`])' --output text)
  D=$(code /db/ready)
  echo "t+$(( $(date +%s)-T0 ))s rds=$S /health=$(code /health) /ready=$(code /ready) /db/ready=$D healthy_targets=$H"
  if [ "$D" != 200 ] && [ $wrote = 0 ]; then
    echo "  write during outage: $(curl --max-time 8 -s -w ' [HTTP %{http_code}]' $E/v1/transfers -H "$J" -d "$BODY")"; wrote=1
  fi
  sleep 3
done 2>&1 | tee -a evidence/D3-rds-reboot.txt
```

Then record the RDS events and the retry:

```bash
{
  aws rds describe-events --source-type db-instance --source-identifier "$CONFIRM_DB_IDENTIFIER" --duration 30 \
    --region "$AWS_REGION" --query 'Events[].[Date,Message]' --output text
  echo "Retry SAME id: $(curl -s -w ' [HTTP %{http_code}]' $E/v1/transfers -H "$J" -d "$BODY")"
  echo "Replay again: $(curl -s -w ' [HTTP %{http_code}]' $E/v1/transfers -H "$J" -d "$BODY")"
  curl -fsS "$E/v1/accounts/1001"; echo; curl -fsS "$E/v1/accounts/1002"; echo
} 2>&1 | tee -a evidence/D3-rds-reboot.txt
```

**What the verified run showed:**

|                            |                                                                                               |
| -------------------------- | --------------------------------------------------------------------------------------------- |
| **RDS status**             | `rebooting` ~56–60 s, then `available`                                                        |
| **RDS events**             | `DB instance shutdown` 05:23:47Z → `DB instance restarted` 05:24:00Z (≈13 s of real downtime) |
| **`/db/ready`**            | 503 for one poll (t+18 s); every other poll 200                                               |
| **`/health`, `/ready`**    | 200 on every poll                                                                             |
| **Healthy ALB targets**    | **2 on every poll** — the ALB checks `/ready` only, so a DB outage never removes targets      |
| **Write during outage**    | 503 `database unavailable`                                                                    |
| **Same ID after recovery** | `replayed:false`, then `replayed:true`; total still 150000                                    |

The downtime window is short, so you may need several polls to catch a 503 — if you never see one, say so in the report; the RDS events still prove the restart.

---

## **Step 10 — Part D: console screenshots**

Take these before cleanup and save them in `docs/images/`.

**RDS → database → Logs & events → Recent events** — shutdown, then restarted:

![RDS events: DB instance shutdown then restarted](images/D1-rds-events-shutdown-restarted.png)

**EC2 → Target groups → targets** — still 2 healthy, 0 unhealthy:

![Target group healthy through the reboot](images/D2-target-group-healthy-through-reboot.png)

**CloudWatch → the stack's log group → search all streams for `"Service Unavailable"`** (with the quotes):

![CloudWatch 503 lines during the reboot](images/D3-cloudwatch-503-during-reboot.png)

**ECS → service → Events** — steady state before the reboot and no task replacement afterwards:

![ECS service events: no task replacement](images/D4-ecs-service-no-task-replacement.png)

---

## **Step 11 — Part D: AWS cleanup (permanent)**

```bash
export ACK_PERMANENT_DELETE=yes
bash scripts/cleanup_aws.sh 2>&1 | tee evidence/D5-aws-cleanup.txt
```

About 10 minutes. **Success check:** `Cleanup complete.` Then confirm nothing billable remains (each line empty or "does not exist"):

```bash
{
aws cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$AWS_REGION" 2>&1 | tail -1
aws ecr describe-repositories --repository-names "$ECR_REPO" --region "$AWS_REGION" 2>&1 | tail -1
aws rds describe-db-instances --region "$AWS_REGION" --query "DBInstances[?starts_with(DBInstanceIdentifier,'seir-m3-lab03')].DBInstanceIdentifier" --output text
aws ec2 describe-nat-gateways --region "$AWS_REGION" --filter Name=state,Values=pending,available --query 'NatGateways[].NatGatewayId' --output text
aws elbv2 describe-load-balancers --region "$AWS_REGION" --query 'LoadBalancers[].LoadBalancerName' --output text
aws ec2 describe-vpcs --region "$AWS_REGION" --filters Name=cidr,Values=10.83.0.0/16 --query 'Vpcs[].VpcId' --output text
} 2>&1 | tee -a evidence/D5-aws-cleanup.txt
```

**CloudFormation → Stacks**, filter status *Deleted*, search `seir-m3-lab03`:

![Stack DELETE_COMPLETE](images/D5-cleanup-stack-delete-complete.png)

---

## **Step 12 — Part E: final audit and local cleanup**

```bash
bash scripts/gate03_audit_local.sh 2>&1 | tee evidence/E-final-audit-and-local-cleanup.txt
docker compose down 2>&1 | tee -a evidence/E-final-audit-and-local-cleanup.txt
```

**Success check:** unbalanced query `(0 rows)`, `missing_ledger_transfers` 0, total 150000. `docker compose down` keeps the volume; delete it with `docker compose down -v` **only** with instructor approval (it permanently deletes the local ledger — and Gate 01's, since they share it).

---

## **Step 13 — Incident report and redaction**

Copy `INCIDENT_REPORT_TEMPLATE.md` to `evidence/INCIDENT_REPORT.md` and fill every section from your evidence files: baselines, the Part B results, HTTP codes and timestamps from Parts C and D, RDS status transitions, final balances, the audit results, and why committed state survived. See the [completed example](../evidence/INCIDENT_REPORT.md).

Redact the text evidence:

```bash
ACCT=$(aws sts get-caller-identity --query Account --output text)
UID_=$(aws sts get-caller-identity --query UserId --output text)
UNAME=$(aws sts get-caller-identity --query Arn --output text | sed 's|.*/||')
MYIP_RE=$(printf '%s' "${ALLOWED_CIDR%/32}" | sed 's/[.]/[.]/g')
sed -i -e "s/$ACCT/[REDACTED_ACCOUNT_ID]/g" -e "s/$UID_/[REDACTED_USER_ID]/g" \
       -e "s|user/$UNAME|user/[REDACTED_IAM_USER]|g" -e "s/$MYIP_RE/[REDACTED_PUBLIC_IP]/g" evidence/*.txt evidence/*.md
grep -rnF -e "$ACCT" -e "$UID_" -e "${ALLOWED_CIDR%/32}" evidence/ || echo CLEAN
sed -n 's/^POSTGRES_PASSWORD=//p' .env | tr -d '\r\n' > pw.tmp && { grep -rlF -f pw.tmp evidence docs || echo 'CLEAN: local password not in evidence'; }; rm -f pw.tmp
```

In screenshots, black out the console header (account name and ID) and any ARN that contains the account ID.

---

## **Deliverables**

| **Item**                                                              | Evidence                                       |
| --------------------------------------------------------------------- | ---------------------------------------------- |
| **Preflight: 18 tests, Compose healthy, `verify.sh` PASS**            | `evidence/A-preflight.txt`                     |
| **Concurrency, idempotency, conflict 409, rollback**                  | `evidence/B-stress-and-audit.txt`              |
| **Local outage: `/db/ready` 503, `/health` 200, recovery**            | `evidence/C-local-outage.txt`                  |
| **Optional RDS reboot: status transitions, endpoint codes, recovery** | `evidence/D1`–`D3-*.txt`, screenshots D1–D4    |
| **Zero unbalanced / missing ledger rows, total 150000**               | `evidence/E-final-audit-and-local-cleanup.txt` |
| **AWS cleanup**                                                       | `evidence/D5-aws-cleanup.txt`, screenshot D5   |
| **Incident report**                                                   | `evidence/INCIDENT_REPORT.md`                  |

---

## **Troubleshooting**

| **Symptom**                                                                      | Cause and fix                                                                                                                                                                                |
| -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`/db/ready` 503 right after `up`, logs show `password authentication failed`** | The `seir-m3-lab03_pgdata` volume was created by Gate 01 with a different password. Reuse that password in `.env`, or delete the volume with instructor approval (`docker compose down -v`). |
| **`AssertionError: Not clean seed state`**                                       | The two balances no longer total 150000 — another process changed the database, or it isn't the seeded lab DB. Recreate the volume with instructor approval.                                 |
| **`AssertionError: Insufficient synthetic balance`**                             | An account is below $25. Recreate the volume with instructor approval.                                                                                                                       |
| **Port 8080 already in use**                                                     | Another lab container is running: `docker ps`, then `docker compose down` in that gate's folder.                                                                                             |
| **Outage script exits with `Did not observe HTTP 503`**                          | The DB stopped and restarted too quickly to sample; re-run it, or use Step 5.                                                                                                                |
| **Unit tests fail with `ModuleNotFoundError`**                                   | You ran them with Windows Python. Use the Docker command in Step 2.                                                                                                                          |
| **Deploy fails at `Database` with "Cannot find version"**                        | The pinned PostgreSQL minor version was retired. Clean up the failed stack and ECR repo, update `EngineVersion` in `infra/gate02.yaml`, redeploy.                                            |
| **Never caught a 503 during the RDS reboot**                                     | Real downtime can be ~10–15 s. Poll faster, or report the RDS events as the evidence.                                                                                                        |
| **Unbalanced ledger rows in any audit**                                          | Stop, preserve evidence and logs, investigate. Do not reset the database first.                                                                                                              |
