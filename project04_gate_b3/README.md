# **SEIR Foundations — Module 3 — Project 04 — Gate B3**

---

## **Private ECS identity enforcement, OPA and TLS**

**Jira:** M3-4 / B3 (story key in Jira)
**Status:** AWS-validated classroom deployment on 2026-12-20. Synthetic financial data only. See the completion record at the end of this file.

Gate B3 promotes the Gate B2 signed-JWT verification and OPA default-deny policy into ECS Fargate, while keeping the banking database inaccessible to agents. It does **not** expose MCP to the internet. An instructor-controlled VPC client task is used for testing. The original A4 unauthenticated MCP service **must be retired** as part of successful cutover.

---

## **The security boundary**

```text
Instructor AWS IAM -> one-off VPC client (ClientSG)
          |
          | TLS, private DNS, bearer access token
          v
B3 Gateway ECS task (GatewaySG) :8000
  [OAuth JWT proxy :8000] ---- localhost ---> [MCPServer :8001]
              |
              +----------- localhost ---> [OPA sidecar :8181]
              |
              | HTTPS, pinned CA + separate bank service token
              v
B3 Banking Read Adapter ECS task (BankSG) :8765
  [FastAPI HTTPS :8765] -> RDS SELECT-only principal -> existing RDS

MCP and OPA ports 8001/8181 are not exposed by task security groups.
Gateway SG has no direct RDS ingress and no database credential.
```

**Ownership:** CrewAI coordinates specialists and LangGraph owns durable incident workflow state in later Gate C; neither is required or silently introduced into the Gate B3 identity gateway. Pydantic validates identity and request contracts.

---

## **IMPORTANT: Current baseline and prerequisites**

1. Lab 03 Gate 02 stack **`seir-m3-lab03-gate02`** exists and RDS schema is migrated.
2. Project 04 Gate A4 stack **`seir-m3-project04-a4`** exists. The `seir_bank_reader` PostgreSQL role has already been provisioned and verified. Gate B3 reuses A4 Secrets Manager values; it does **not** need RDS admin credentials.
3. You have AWS CLI v2, Docker, OpenSSL, Python3, and appropriate CloudFormation/ECR/ECS/IAM/SecretsManager/RDS permissions.
4. A real OIDC-compatible authorization server has been configured to issue **RS256 JWT access tokens** with issuer, audience, signed `scope`, roles, `account_ids`, `client_id`/`azp`, `exp`, `iat` and `nbf`. This project's current verifier does not accept opaque tokens or arbitrary non-RS256 identity-provider token formats. If your IdP cannot issue these claims, adapt mapping and policy before deploying. Do **not** mint JWTs in the gateway.
5. VPC tasks need outbound connectivity to the issuer's HTTPS JWKS location (existing lab NAT can provide this). JWT signatures and audience must be checked for every call.
6. A4's original MCP listener is still a bypass until explicitly scaled to zero. B3 validation must prove its retirement, and future A4 CloudFormation updates must reconcile the intentional service desired-count drift.

---

## **TLS choice and limitations**

This teaching package creates a **7-day private classroom CA** and two signed server certificates with DNS SANs:

- `mcp-auth.seir-b3.internal` (client to B3 JWT proxy);
- `bank.seir-b3.internal` (B3 gateway to bank adapter).

The CA certificate is injected into trusted ECS clients; private keys are injected at runtime through Secrets Manager. `httpx` verifies peer identity and certificate chain. No `verify=False` or trust-all mode exists in the B3 bank client.

This **does not implement mTLS** or AWS-managed certificate rotation. It is a short-lived classroom TLS design, not production PKI; static shared service secret and locally originated CA should be replaced by workload identity and managed private cert lifecycle in a hardened follow-up. ECS Service Connect with AWS Private CA is a supported AWS-managed alternative, which should be considered for long-lived deployments. Never leave the seven-day certificate running indefinitely.

---

## **Local verification before AWS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
bash -n scripts/*.sh

# With Docker installed:
docker build -f Dockerfile.gateway -t seir-b3-gateway .
docker build -f Dockerfile.bank -t seir-b3-bank .
docker build -f Dockerfile.opa -t seir-b3-opa .
docker run --rm seir-b3-opa test /policies -v
```

OPA's policy suite tests run inside the pinned OPA image. Python tests alone are **not** a substitute for policy-engine tests.

---

## **Deployment steps — synthetic sandbox ONLY**

```bash
export AWS_REGION=us-east-1
export BASE_STACK=seir-m3-lab03-gate02
export A4_STACK=seir-m3-project04-a4
export B3_STACK=seir-m3-project04-b3
export CONFIRM_ACCOUNT_ID=YOUR_12_DIGIT_ACCOUNT_ID

# These MUST match the classroom issuer, or a real IdP app registration and JWKS.
export MCP_AUDIENCE='https://mcp-auth.seir-b3.internal/mcp'

# 1) Generate the seven-day classroom certificate bundle and save in Secrets Manager.
export B3_TLS_SECRET_NAME='seir/m3/project04/b3/classroom-tls'
export ACK_B3_EPHEMERAL_TLS=yes
bash scripts/create_lab_tls_secret.sh

# 2) Create the classroom issuer. A fresh run also creates the gateway and
# reviewer client secrets and prints MCP_ISSUER, MCP_JWKS_URL,
# GATEWAY_CLIENT_SECRET_ARN, and REVIEWER_CLIENT_SECRET_ARN. Use
# update_classroom_issuer.sh only when the issuer function already exists
# from an earlier deploy.
export ACK_B3_CLASSROOM_ISSUER=yes
bash scripts/deploy_classroom_issuer.sh
export MCP_ISSUER='https://YOUR_ISSUER_FUNCTION_URL'
export MCP_JWKS_URL='https://YOUR_ISSUER_FUNCTION_URL/jwks.json'

# 3) Deploy the B3 add-on ECS services, 3 ECR images and private DNS.
# The stack also creates the D2 signed-log groups for jwt, opa, and mcp.
export ACK_B3_PRIVATE_ONLY=yes
export ACK_SYNTHETIC_ONLY=yes
export GATEWAY_CLIENT_SECRET_ARN='arn:aws:secretsmanager:REGION:ACCOUNT:secret:...'
export D2_JWT_SECRET_ARN='arn:aws:secretsmanager:REGION:ACCOUNT:secret:...'
export D2_OPA_SECRET_ARN='arn:aws:secretsmanager:REGION:ACCOUNT:secret:...'
export D2_MCP_SECRET_ARN='arn:aws:secretsmanager:REGION:ACCOUNT:secret:...'
bash scripts/deploy.sh

# 4) Run one-off negative authorization/TLS test *inside* the VPC.
bash scripts/run_negative_smoke.sh

# 5) Test POSITIVE IdP-issued token and account-scoped OPA decisions
# using an authorized client inside the VPC (see instructor guide).

# 6) Only when B3 positive+negative tests pass, retire the legacy A4 MCP service.
export ACK_RETIRE_A4_MCP=yes
export ACK_B3_POSITIVE_TEST_PASSED=yes
export ACK_B3_NEGATIVE_TEST_PASSED=yes
bash scripts/retire_legacy_a4.sh

# 7) Confirm two B3 ECS services running AND A4 legacy MCP service running count zero.
bash scripts/verify.sh
```

The TLS bootstrap refuses an existing TLS secret. The issuer deploy refuses an existing issuer function or issuer secrets. The B3 deploy refuses an existing B3 CloudFormation stack and existing ECR repositories. CloudFormation stack create fails if the D2 log-group names already exist. Investigate failures and partial creation before retrying.

---

## **Required positive authorization checks (manual until IdP configuration is connected)**

From a private authorized client with the B3 CA installed, call `https://mcp-auth.seir-b3.internal:8000/mcp` using an IdP-issued JWT whose audience is the dedicated B3 MCP resource. Authorization must be present on **every** HTTP request. Validate the MCP handshake and two tool calls (`get_account_summary` / `get_transaction_history`) with an allowed account 1001. Repeat with an unpermitted account 9999, wrong audience, expired JWT, an invented write tool, and OPA unavailable. Expected outcomes: permitted 200/tool response, unauthorized 401 or policy 403, policy error 503. Check matched `correlation_id`s in CloudWatch.

The one-off `run_negative_smoke.sh` verifies only unauthorized 401 and TLS certificate-chain/hostname validation, not positive IdP flow or policy full integration. **Do not mark the Gate complete solely on a successful negative smoke task.**

---

## **Cutover safety**

The A4 old `mcp.seir.internal:8000` endpoint is unprotected by B2 policy, even though limited to its original smoke security group. No Gate B3 claim of non-bypassable access is valid while that service has running tasks.

`retire_legacy_a4.sh` sets the original A4 MCP service desired count to zero using the AWS CLI after checking B3 service running count. It deliberately causes CloudFormation drift in the A4 stack; record this in your change ticket and do not reapply the original A4 stack without reconciling it. The legacy banking read adapter may remain deployed for prior lab validation, but use only B3 gateway for authorized investigations.

---

## **Evidence / definition of done**

- B3 Bank and Gateway ECS services each have desired/running >=1; no public IP, no ALB created.
- Only proxy port 8000 is reachable from the designated ClientSG; MCP 8001 and OPA 8181 have no ingress.
- Both network hops use hostname-verified TLS; private cert is active, valid and rotated before expiry.
- Gateway has no DB credentials and no direct RDS network access.
- Banking adapter uses SELECT-only DB identity (verify independently; no INSERT/UPDATE/DELETE).
- Real issuer JWT valid path succeeds with authorized account; wrong audience, forged role, expired token and out-of-scope account fail.
- OPA outage gives deny/unavailable, never allow.
- No user bearer token is forwarded to the bank; only separately scoped bootstrap service identity is used.
- A4 legacy MCP service has zero running tasks, validated via `scripts/verify.sh`.
- Audit logs include correlation IDs and omit secret strings, tokens, banking response bodies.

---

## **Cleanup**

```bash
export ACK_B3_DELETE=yes
bash scripts/cleanup.sh
```

The cleanup script deletes the B3 CloudFormation stack only. It **does not delete the Lab 03 RDS instance, A4 stack, existing ledger or the TLS secret and ECR images**. Delete residual lab ECR images and TLS secrets only after ownership and dependency checks. The legacy A4 service remains disabled unless deliberately restored under controlled authorization.

---

## **Gate B3 completion record (T.I.Q.S., 2026-12-20)**

**Result: live positive and negative checks passed, and the legacy A4 MCP service was scaled to zero.** Lab 03, the A4 bank service, the B3 services, the classroom issuer, and the TLS secret stay up for later gates.

The classroom issuer is a separate RS256 Lambda Function URL. It publishes a public JWKS and issues client-authenticated access tokens with `nbf`, `scope`, `roles`, `account_ids`, and `client_id`. The gateway verifies those tokens and does not hold the signing key.

Student fixes required for this deployment:

- Cloud Map A records register only `RegistryArn`.
- OPA 1.10.1 rejects `--log-level=warn`; the sidecar uses `--log-level=error`.
- TLS generation accounts for this Windows OpenSSL config, Git Bash path conversion, and the AWS CLI file URI.
- B3 launchers enable INFO logging so audit records reach CloudWatch.
- The positive smoke client requests metadata from the MCP path, not from the hostname.

Live results are in [**`evidence/b3-live-proof.txt`**](evidence/b3-live-proof.txt). Positive smoke printed `B3_POSITIVE_SMOKE_OK`. Negative smoke printed `B3_NEGATIVE_SMOKE_OK`. OPA outage printed `B3_OPA_OUTAGE_OK`. `scripts/verify.sh` confirmed both B3 services running and the A4 MCP service at zero.

The 2026-12-20 record above is the original B3 result. A 2026-12-21 retest replaced the shared bank token with a bank-audience workload token, added the adapter `account_ids` check, and carried one correlation id through the proxy, gateway, and bank. Live proof correlation `cfac5b9f-e127-42f6-900f-b5c39bb84d4b` printed `OPEN_ITEMS_PROOF_OK` for both the MCP and bank modes. Classroom certificates were rotated and now expire 2026-12-28 04:39 GMT. See [**`evidence/b3-open-items-retest.txt`**](evidence/b3-open-items-retest.txt).

---

## **Screenshots**

The unit-test and local-run images come from the workstation. The AWS console and live-run images come from a second, disposable deployment on 2026-12-21. Account IDs, the console identity, account-bearing ARNs, security group IDs and local paths are removed. See the [**Artifacts section of the Lab 04 README**](../README.md#artifacts) for how the images were made.

**1. Unit tests: 66 passed**

![Unit tests: 66 passed](images/01-unit-tests.png)

**2. Classroom issuer, B3 deploy and the negative smoke, ending in B3_NEGATIVE_SMOKE_OK**

![Classroom issuer, B3 deploy and the negative smoke, ending in B3_NEGATIVE_SMOKE_OK](images/02-issuer-deploy-negative-smoke.png)

**3. Positive authorization smoke inside the VPC: 18 checks, ending in B3_POSITIVE_SMOKE_OK**

![Positive authorization smoke inside the VPC: 18 checks, ending in B3_POSITIVE_SMOKE_OK](images/03-positive-smoke.png)

**4. CloudFormation: Lab 03, A4 and B3 stacks, all CREATE_COMPLETE (AWS console)**

![CloudFormation: Lab 03, A4 and B3 stacks, all CREATE_COMPLETE (AWS console)](images/04-cloudformation-stacks.png)

**5. B3 stack overview (AWS console)**

![B3 stack overview (AWS console)](images/05-b3-stack-info.png)

**6. B3 stack resources, 23 in total (AWS console)**

![B3 stack resources, 23 in total (AWS console)](images/06-b3-stack-resources.png)

**7. ECS cluster with five services running: Lab 03 at 2/2, and the A4 and B3 bank, MCP and gateway services at 1/1. The legacy A4 MCP service is still running here and is retired later (AWS console)**

![ECS cluster with five services running: Lab 03 at 2/2, and the A4 and B3 bank, MCP and gateway services at 1/1. The legacy A4 MCP service is still running here and is retired later (AWS console)](images/07-ecs-services-running.png)

**8. CloudWatch smoke stream: B3_NEGATIVE_SMOKE_OK (AWS console)**

![CloudWatch smoke stream: B3_NEGATIVE_SMOKE_OK (AWS console)](images/08-cloudwatch-negative-smoke-log.png)

**9. CloudWatch positive stream ending in B3_POSITIVE_SMOKE_OK (AWS console)**

![CloudWatch positive stream ending in B3_POSITIVE_SMOKE_OK (AWS console)](images/09-cloudwatch-positive-smoke-log.png)

---

## **Vendor documentation**

- [**MCP authorization specification**](https://modelcontextprotocol.org/specification/2026-07-28/basic/authorization)
- [**Amazon ECS Service Connect TLS**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-connect-tls.html)
- [**Open Policy Agent on Docker**](https://www.openpolicyagent.org/docs/deploy/docker)
