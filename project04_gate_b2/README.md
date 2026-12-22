# **SEIR Foundations — Module 3 — Project 04 — Gate B2**

---

## **OAuth JWT validation + OPA/Rego authorization for MCP tools**

**Jira:** M3-4 (Gate B epic), B2 story (see Jira issue), after Gate A4.  **Status:** offline-validated implementation and local test harness; *not* deployed to ECS.  **Synthetic banking data only.**

### **What this gate adds**

Gate A4: private MCP server, internal shared credential and banking read adapter. B2 adds a **separate fail-closed OAuth resource-server proxy** in front of the existing MCP HTTP endpoint, with RSA-signed JWT verification and OPA policy checks before `tools/call` can reach it.

```text
Authenticated MCP client
   | every HTTP request: JWT RS256 / dedicated audience / issuer / exp / nbf
   v
B2 authorization proxy (HTTP /mcp, protected)
   | tools/call: Pydantic strict tool/account/purpose contract
   v
OPA policy (local sidecar / loopback REST): role + scope + account grants
   |  allow ONLY
   v
A4 MCPServer (loopback 127.0.0.1:8001/mcp, stateless)
   | existing fixed-route A4 read client, independent service token
   v
A4 bank-read FastAPI -> SELECT-only RDS principal
```

### **Security rules**

- Reject unsigned, invalidly signed, incorrectly issued, wrong-audience, expired, not-yet-valid and unsupported-algorithm tokens. Pin RS256 and the HTTPS issuer + same-origin JWKS location. Do not fetch JWKS URLs from untrusted token headers.
- Require a dedicated gateway `aud`. Reject ID tokens when marked as ID tokens; configure the provider to issue audience-bound **access tokens** with signed `roles`, `scope`, `account_ids` and `client_id` claims. Confirm the actual provider's JWT claim schema before live use.
- `get_account_summary` and `get_transaction_history` only. Read-only access requires `banking:read`, a recognized investigator/observer role and explicit account entitlement. No wildcard account claim. The tool's requested `purpose` is a constrained policy field, not identity evidence; it is removed before reaching A4.
- **All HTTP requests require a bearer token.** Gate B2 implements POST-only, stateless MCP; GET/SSE session endpoints and JSON-RPC batch requests are intentionally rejected. B3 must confirm SDK client transport interoperability before enabling external clients.
- OPA must be loopback or HTTPS. Missing, invalid, unreachable or undefined OPA decisions deny/fail closed; no local 'allow' fallback.
- The OAuth client token never goes to the A4 MCP backend, and never goes to the banking adapter. A4's independent service credential is still used for gateway→banking, to be replaced with workload identity and TLS in B3.
- **Non-bypassable deployment is mandatory:** A4 MCP server must bind localhost alongside B2 proxy, or be reachable solely from B2 via independently enforced ECS security group. Do not run A4's old public-address `deployment.serve_mcp` on the same client-accessible interface. B2 does not yet change CloudFormation—B3 owns those infrastructure changes.
- The legacy Lab03 HTTP ALB and its unauthenticated routes remain separate risks. Do not claim this gate secures them.

### **Local prerequisites and tests**

Python 3.12+, OPA binary (for Rego tests), and an A4 source checkout for the optional end-to-end test. The included Python tests run without AWS or a live IdP using a generated 2048-bit RSA test key, mock JWKS signer and mock HTTP OPA decision API. No test private key is shipped.

```bash
cd project04_gate_b2
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q

# Optional, if OPA binary installed
opa test policies -v
```

### **Optional connected local demonstration**

The Python tests do not exercise an actual MCP SDK. For a live demonstration, install the Gate A4 requirements, configure A4's existing protected bank-read adapter and seed synthetic database, and deploy a standards-capable OAuth authorization server that signs JWT access tokens as documented in `b2/identity.py`. Choose HTTPS issuer and JWKS URLs, distinct gateway audience and account entitlements. Avoid fake IdP credentials outside the mocked unit tests.

```bash
# Terminal 1: OPA, loopback only; policy bundle mounted from this folder
opa run --server --addr 127.0.0.1:8181 policies/banking.rego

# Terminal 2: A4 private MCP server; current directory should allow import of gateway.server
export B2_LOOPBACK_ONLY=yes
python scripts/start_private_mcp.py

# Terminal 3: B2 auth proxy, from Gate B2 directory
export MCP_ISSUER='https://your-idp.example/real-issuer'
export MCP_JWKS_URL='https://your-idp.example/real-issuer/jwks'
export MCP_AUDIENCE='https://mcp.your-domain.example/mcp'
export B2_LOOPBACK_ONLY=yes
python -m b2.serve
```

**Note:** issuer/JWKS examples are placeholders; discover the configured provider's real URLs. For this demonstration, A4 modules must be importable (`PYTHONPATH`/checkout) and the service credential configured, and MCP SDK version compatibility must be validated. Only access the B2 proxy over loopback unless a secure HTTPS ingress and isolation has been deployed in B3.

### **Gate B2 acceptance**

1. Authorized principal reads synthetic accounts they are entitled to; authenticated principal cannot read another account.
2. Forged, expired, wrong-issuer, wrong-audience and unsupported-algorithm tokens get HTTP 401.
3. Missing tool, unsupported tool, extra tool arguments and JSON batches are rejected.
4. OPA undefined, down or malformed returns a failure, **not authorization**.
5. No raw client JWT is forwarded upstream; `BANK_READ_TOKEN` remains independent and private.
6. Audit log includes correlation ID, method, allow/deny/error and duration—**never the token or account balance**.
7. `opa test policies -v` passes (requires installed OPA); actual MCP SDK client can invoke approved tool through the proxy (requires live integration).
8. Confirm network controls prevent bypassing the B2 proxy; B3 owns ECS/TLS deployment.

### **Explicitly deferred to B3**

OIDC provider provisioning and real token issuance, HTTPS ALB/listeners, CloudFormation/ECS service updates, service-to-service workload identity, TLS on all internal paths, protected resource metadata on the final HTTPS hostname, CloudWatch integration and a fully managed ingress boundary. The adapter's legacy shared token is not an end-user authorization scheme.

---

## **Gate B2 completion record (T.I.Q.S., 2026-12-20)**

**Result: all 8 acceptance items met**, locally. No AWS change was made. The Lab 03 and A4 stacks stay up for B3.

### **How it was verified**

```bash
# Unit tests
docker run --rm -v "$PWD:/src" -w /src python:3.12-slim-bookworm \
  sh -c "pip install -q -r requirements.txt && python -m pytest -q"

# Policy tests
opa test policies -v

# Loopback proof: disposable PostgreSQL 16.16, A4 MCP, real OPA, B2 proxy, MCP SDK client
bash scripts/b2_live_proof.sh
```

The loopback proof uses a disposable HTTPS JWKS issuer inside the proof container. That issuer is not the instructor identity provider required for B3. The audience is the B1 MCP resource `https://mcp-auth.seir-b3.internal/mcp`.

Student additions: `scripts/b2_live_proof.sh`, `scripts/b2_live_demo.py`, `scripts/b2_local_issuer.py`, `scripts/b2_bank_spy.py`, and `scripts/b2_proxy_launch.py`.

### **Acceptance**

| **#** | Item                                                                     | Result                                                                                                                                                                                                                                                  |
| ----- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **1** | Entitled account read succeeds; another account is denied                | Live proof: account 1001 summary and history succeeded. Account 1002 returned 403.                                                                                                                                                                      |
| **2** | Forged, expired, wrong-issuer, wrong-audience, unsupported algorithm     | Unit tests returned 401 for expired, wrong-issuer, wrong-audience, and unsupported algorithm. A follow-up proxy check returned 401 for a token signed by a different RSA key. Live proof: missing token, bank audience, and expired token returned 401. |
| **3** | Missing tool, unsupported tool, extra arguments, JSON batch              | Unit tests rejected an unsupported tool and a JSON batch. A follow-up proxy check rejected a missing tool name and an extra `sql` argument with 400. Live `transfer_funds` returned 400.                                                                |
| **4** | OPA undefined, down, or malformed fails closed                           | Unit tests raise `PolicyUnavailable`. The proxy maps that to 503.                                                                                                                                                                                       |
| **5** | Client JWT is not forwarded; bank service token stays separate           | Unit test asserts no upstream `Authorization`. Live bank reads carried the service token and no client `Authorization` header.                                                                                                                          |
| **6** | Audit has correlation ID, method, outcome, duration; no token or balance | Live proxy audit contained correlation IDs and did not contain the access token, balance, or display name.                                                                                                                                              |
| **7** | `opa test` passes; MCP SDK client can call an approved tool              | `opa test` 4/4. SDK listed the two tools and read account 1001 through the proxy.                                                                                                                                                                       |
| **8** | Network controls prevent bypassing the proxy                             | Proxy, MCP upstream, and OPA bound only to `127.0.0.1`. The loopback MCP port still answers without a JWT, so B3 must keep that port off the client security group.                                                                                     |

### **Still open from the B1 review**

The bank adapter still authorizes the shared service token and does not check `account_ids`. Account isolation in this gate is the gateway policy plus the loopback bind. The B2 principal and audit models are still narrower than the B1 contract. Those items stay open for later gates.

Evidence: [**`evidence/b2-live-proof.txt`**](evidence/b2-live-proof.txt). Unit tests: **22 passed**. The follow-up proxy check covered a forged signature, a missing tool name, and an extra tool argument.

---

## **Screenshots**

These images come from local runs on the workstation. Account IDs, the console identity, account-bearing ARNs, security group IDs and local paths are removed. See the [**Artifacts section of the Lab 04 README**](../README.md#artifacts) for how the images were made.

### **1. Unit tests: 22 passed**

![Unit tests: 22 passed](images/01-unit-tests.png)

### **2. OPA policy tests**

![OPA policy tests](images/02-opa-policy-tests.png)

### **3. Loopback proof: disposable PostgreSQL, A4 MCP, real OPA, B2 proxy and MCP SDK client**

![Loopback proof: disposable PostgreSQL, A4 MCP, real OPA, B2 proxy and MCP SDK client](images/03-loopback-live-proof.png)
