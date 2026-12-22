# **SEIR Foundations — Module 3 / Project 04 / Gate B1**

---

## **OAuth/OIDC identity architecture and trust boundaries**

**Jira:** M3-4 (Gate B epic); M3-11 (B1 story)  
**Status:** Architecture reviewed for Gate B1 by T.I.Q.S. on 2026-12-20. Not deployed or integration-tested. See [**section 10**](#10-gate-b1-review-record).  
**Baseline:** Gate A4 private ECS/Fargate MCP gateway (port 8000), protected Banking Read Adapter (port 8765), existing Lab 03 banking service, and synthetic PostgreSQL on RDS. Gate A4 has private Cloud Map routing and a shared bootstrap service credential, which Gate B must replace. The existing Lab 03 public HTTP ALB and unauthenticated account endpoint are legacy lab surfaces and must not be treated as secured by B1.

---

## **1. Architectural decisions**

- **Option A remains mandatory:** MCP gateway -> protected Banking FastAPI adapter -> PostgreSQL RDS. No direct database route or database credentials in the MCP gateway.
- **MCP is an OAuth protected resource**, not an OAuth authorization server. Use a standards-capable IdP/authorization server, and publish MCP Protected Resource Metadata (RFC 9728), with authorization-server discovery.
- **Client authentication is not permission.** MCP gateway validates tokens, and the OPA authorization decision (in B2) evaluates subject, tenant, tool, account resource, purpose and scopes. The gateway enforces the result, default deny.
- **No token passthrough.** An MCP user access token issued for the gateway must not be forwarded to the Banking Read Adapter. Gateway authenticates to adapter with a separate audience-bound workload token or equivalent independently verified service identity; pass delegated actor context only through a tamper-resistant, explicitly trusted mechanism. Do not accept arbitrary actor headers as proof.
- **Workflow standard:** CrewAI coordinates agents; LangGraph alone owns durable incident workflow state; Pydantic v2 strict contracts at boundaries. Neither framework is required to validate inbound MCP client identity.
- **Transport:** HTTPS for MCP clients and TLS for internal service links; evaluate ECS Service Connect TLS with AWS Private CA for internal links in B3. Private subnets and security groups alone are not transport encryption.
- **Authentication must occur for every HTTP request**, including Streamable HTTP sessions, not just once per session.

---

## **2. Logical trust-boundary view**

![B1 logical trust-boundary view. The gateway validates the token, asks OPA for a decision, and calls the bank with a new service identity. A deny returns a sanitized result and the client token never goes downstream.](diagrams/b1-trust-boundary-view.svg)

---

## **3. Identity planes**

| **Plane**                          | Credential                                                                          | Verifies                                                | Never permitted                                                                |
| ---------------------------------- | ----------------------------------------------------------------------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------------ |
| **Human/interactive MCP client**   | OAuth access token, authorization-code + PKCE                                       | Issuer, signature, `aud`, `exp`, `nbf`, scopes, subject | Substituting an ID token for access token; sending access token to banking API |
| **Automated MCP client**           | Audience-bound client credential or workload identity according to IdP capabilities | Workload identity, allowed scopes, resource             | Impersonating end-user or skipping policy                                      |
| **MCP gateway -> Banking adapter** | Distinct workload token/mTLS identity                                               | Gateway service identity, service audience              | Blindly trusting `X-Actor` headers or raw client bearer token                  |
| **Banking adapter -> RDS**         | DB SELECT-only account for investigative reads                                      | PostgreSQL grants, fixed allowlisted SQL                | INSERT, UPDATE, DELETE, arbitrary SQL                                          |
| **AWS task execution**             | Dedicated ECS IAM execution/task roles                                              | ECR/secrets/logs permissions                            | Wildcard IAM permissions; DB credentials on MCP task                           |

---

## **4. Minimum Pydantic contracts**

- `AuthenticatedPrincipal`: `subject`, `issuer`, `audience`, `scopes`, `client_id`, `tenant_id` (if supported), `token_id_hash` (never raw JWT).
- `ToolAuthorizationRequest`: `correlation_id: UUID`, `principal`, `tool_name` enum, `resource_account_id`, `purpose`, `timestamp`, `request_schema_version`.
- `PolicyDecision`: `decision_id: UUID`, `allow: bool`, `reason_code` enum, `policy_version`, `correlation_id`.
- `AuditEvent`: `timestamp`, `correlation_id`, `subject_hash`, `client_id`, `tool`, `resource_hash`, `decision`, `policy_version`, `outcome`, `duration_ms`.

Model config at trust boundaries: `ConfigDict(strict=True, extra='forbid')`. Validate token claims cryptographically *before* constructing the principal; Pydantic is not a replacement for JWT signature verification.

---

## **5. Tool access policy goals**

| **Role**                    | Account summary     | Transaction history | Integrity check | Transfer / SQL |
| --------------------------- | ------------------- | ------------------- | --------------- | -------------- |
| **Ledger observer**         | Approved account(s) | Approved account(s) | Maybe           | Deny           |
| **Fraud investigator**      | Approved account(s) | Approved account(s) | Allow           | Deny           |
| **Compliance reviewer**     | Redacted            | Redacted            | Allow           | Deny           |
| **Unknown / no credential** | Deny                | Deny                | Deny            | Deny           |

Account/resource-level authorization must be enforced in the banking read adapter as defense in depth. A simple service-wide shared token cannot authorize access to individual accounts. For B1, access to all tools should remain disabled if claims or account mapping are not established.

---

## **6. Threats and controls**

| **Threat**                                    | Required control and evidence                                                                                                                     |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Valid JWT with wrong audience**             | Reject 401; decision and issuer logged without token                                                                                              |
| **Expired or not-yet-valid token**            | Reject 401, with bounded clock skew                                                                                                               |
| **Forged JWT or `alg=none`**                  | Reject 401; pin allowed algorithms and trusted JWKS issuer                                                                                        |
| **Claimed role via tool text or user prompt** | Ignore; derive identity and privileges from cryptographically validated claims + policy                                                           |
| **Valid principal accessing another account** | Deny 403 via resource-level policy, also enforced downstream                                                                                      |
| **Token passed to downstream service**        | Prohibit; test that gateway->bank Authorization never equals client bearer                                                                        |
| **OPA unavailable or undefined response**     | Deny; audit the policy outage; fail closed                                                                                                        |
| **Policy decision tampering**                 | Separate policy service/identity, authenticated private connections and versioned bundles                                                         |
| **Replay or duplicate call**                  | Verify authorization on every call; rate limit and correlate; read operations remain non-mutating                                                 |
| **Request/response log leaks**                | Redact JWTs, credentials, full banking payloads; emit minimal structured audit                                                                    |
| **Existing Lab03 public HTTP endpoints**      | Inventory legacy surface; do not rely on gateway protection to secure it. Plan independent lockdown/HTTPS work without breaking training exercise |

---

## **7. Four delivery gates**

### **B1 — Architecture and identity contracts (this deliverable)**

- Select instructor-managed IdP (do not hardcode provider); identify distinct audience/resource identifiers for MCP gateway and bank adapter.
- Define discovery metadata, token validation rules, roles and scopes, model contracts, threat model, and negative-test inventory.
- Document migration from A4 bootstrap secret, no public enablement.

### **B2 — OIDC verifier, OPA/Rego policy and enforcement**

- Implement issuer-bound JWKS validation, allowed JWT algorithms, expiry/audience/scope checks and protected resource metadata.
- Implement OPA decision adapter with default-deny policies and tests, plus resource-level authorization.
- Remove A4 shared secret from *user access*. Replace gateway->bank authentication with a separate audience-bound service identity.

### **B3 — ECS deployment and TLS**

- Deploy hardened gateway + policy service with versioned bundles and Secrets Manager/KMS.
- Add HTTPS external ingress only after B2 identity tests pass; internal TLS via Service Connect/Private CA or another supported authenticated TLS path.
- Verify SG restrictions, IAM separation, CloudWatch logging, alarms and rollback.

### **B4 — Adversarial identity and policy tests**

- Wrong issuer/audience, bad signature, expired token, account scope violation, unknown tool, malformed Pydantic contract, policy outage, token passthrough and prompt role spoofing.
- Collect correlated deny/allow evidence and final security review.

---

## **8. Gate B1 definition of done**

- [ ] Identity and trust-boundary diagram reviewed.
- [ ] IdP integration and *separate* resource audiences selected.
- [ ] Access token verification rules and discovery endpoints specified.
- [ ] Gateway-to-bank identity is distinct; token passthrough explicitly forbidden.
- [ ] Account-level authorization is specified at both gateway and adapter.
- [ ] Pydantic contracts and audit fields approved.
- [ ] Known A4 shortcomings documented and no unsupported production-security claims.
- [ ] B2 negative test matrix ready.

---

## **9. Source references (checked December 2026)**

- [**MCP authorization (2026-07-28)**](https://modelcontextprotocol.org/specification/2026-07-28/basic/authorization)
- [**MCP authorization security considerations**](https://modelcontextprotocol.org/specification/2026-07-28/basic/authorization/security-considerations)
- [**OPA named-policy decision API**](https://www.openpolicyagent.org/docs/rest-api)
- [**ECS Service Connect TLS**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-connect-tls.html)

**Important:** This architecture document does not certify the A4 AWS deployment or B1 identity integration as implemented.

---

## **10. Gate B1 review record**

**Reviewer:** T.I.Q.S. **Date:** 2026-12-20. **Course source:** SEIR-Foundations `0d8ada2`, `project04_gate_b1/architecture.md`.

This review selects the identity design for later gates. It does not deploy an identity provider, change the running A4 stack, or enable a public MCP endpoint.

### **Baseline confirmed**

On 2026-12-20 the Lab 03 stack `seir-m3-lab03-gate02` was `CREATE_COMPLETE` and the A4 stack `seir-m3-project04-a4` was `UPDATE_COMPLETE`. Both A4 services were desired/running 1/1 with `assignPublicIp=DISABLED`. The A4 evidence remains [**`../project04_gate_a4/evidence/a4-live-deployment.txt`**](../project04_gate_a4/evidence/a4-live-deployment.txt).

### **Selected IdP integration**

The provider is instructor-managed and is not compiled into the gateway. B2 and B3 read the issuer from configuration:

| **Setting**        | Meaning                                                                  |
| ------------------ | ------------------------------------------------------------------------ |
| **`MCP_ISSUER`**   | HTTPS issuer. Compared exactly after the verifier's trailing-slash trim. |
| **`MCP_JWKS_URL`** | HTTPS JWKS URL on the same origin as the issuer.                         |
| **`MCP_AUDIENCE`** | Dedicated MCP resource identifier.                                       |

The selected provider must issue **RS256 JWT access tokens**. Opaque tokens are out of scope for the B2 verifier. The gateway must not mint tokens. Required access-token claims: `iss`, `sub`, `aud`, `exp`, `iat`, `nbf`, `scope`, `roles`, `account_ids`, and `client_id` or `azp`. `token_use=id` is rejected. A provider that cannot issue these claims needs an explicit mapping review before B3.

Interactive clients use authorization code with PKCE. Automated clients use an audience-bound client credential from the same issuer. Both receive an access token whose audience is the MCP resource, not the bank resource.

### **Selected resource audiences**

These identifiers are distinct. A token minted for one resource is rejected by the other.

| **Resource**             | Identifier                                | Who may present it             |
| ------------------------ | ----------------------------------------- | ------------------------------ |
| **MCP gateway**          | `https://mcp-auth.seir-b3.internal/mcp`   | MCP client access token        |
| **Banking read adapter** | `https://bank.seir-b3.internal/bank-read` | Gateway workload identity only |

The MCP identifier is the B3 private resource URI. `MCP_AUDIENCE` must be set to that value at B3 deploy time. The bank identifier is reserved now so the gateway token cannot be reused downstream. The course B3 package still authenticates the gateway to the bank with the separate `BANK_READ_TOKEN` secret over TLS. That secret is a distinct service credential, and it is not yet the bank-audience workload token specified here. B3 must keep the client bearer token off the bank hop. Replacing the shared bank secret with the bank-audience identity remains required before any production claim.

### **Discovery and token verification**

MCP protected-resource metadata, RFC 9728, is published at `/.well-known/oauth-protected-resource` on the advertised HTTPS MCP host:

- `resource`: `https://mcp-auth.seir-b3.internal/mcp`
- `authorization_servers`: the configured `MCP_ISSUER`
- `bearer_methods_supported`: `header`
- `scopes_supported`: `banking:read`

Clients discover the authorization server from that issuer using OpenID Connect discovery or RFC 8414 metadata. The client sends the RFC 8707 `resource` parameter for the MCP identifier. Access tokens travel only in the `Authorization: Bearer` header, on every HTTP request. Query-string tokens are rejected.

Verification rules for B2:

1. Reject a missing, non-Bearer, or comma-joined authorization header with 401.
2. Accept only compact JWTs. Pin algorithm `RS256`. Reject `none`, `HS256`, and any other algorithm.
3. Resolve the signing key from the pinned JWKS URL. Do not follow a `jku` or other key URL from the token.
4. Require `iss`, `sub`, `aud`, `exp`, `iat`, and `nbf`. Allow at most 30 seconds of clock skew.
5. Require `aud` to equal the MCP resource identifier. Reject the bank audience and any other audience.
6. Reject ID tokens.
7. Build the principal only after cryptographic verification. Pydantic validation happens after that check.
8. Fail closed. A JWKS fetch failure is 401 or 503, never an allow.

`tools/list` requires scope `banking:read`. `tools/call` also requires an OPA allow.

### **Roles, scopes, and account checks**

The only tool scope in this project is `banking:read`.

| **Role claim**                                | B2 policy                                               |
| --------------------------------------------- | ------------------------------------------------------- |
| **`ledger_observer`**                         | Allow summary and history for accounts in `account_ids` |
| **`fraud_investigator`**                      | Allow summary and history for accounts in `account_ids` |
| **`compliance_reviewer`**                     | Deny until a later policy version implements redaction  |
| **Missing, unknown, or prompt-supplied role** | Deny                                                    |

`account_ids` is an explicit list of positive integers from the verified token. There is no wildcard. Purpose is one of `investigation`, `audit`, or `operations`. Purpose is policy context, not identity.

Gateway enforcement is necessary and not sufficient. The banking adapter must also refuse an account that is outside the caller's grant. The current A4 adapter, and the course B3 adapter, authorize only the shared `X-Internal-Service-Token`. They do not check `account_ids`. That downstream check is a required follow-on. Until it exists, account isolation depends on the gateway policy and on keeping the bank port reachable only from the gateway.

If claims or the account mapping are missing, every tool stays denied.

### **Gateway-to-bank identity**

The client access token stops at the MCP resource server. The gateway calls the bank with a different credential. The bank rejects the client bearer token, an `X-Actor` header, and a tool argument that claims a role. Correlation IDs may be forwarded only with the service credential, which is the A4 rule already in `bank_read/app.py`.

### **Contracts approved for B1**

The section 4 contracts are the design baseline. Strict models, `extra='forbid'`, no raw JWT, no balance, no display name.

The course B2 models are a narrower implementation and must be widened or explicitly mapped in B2:

| **B1 field**                                                                      | Course B2 status                                                          |
| --------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| **Principal `audience`, `tenant_id`, `token_id_hash`**                            | Not stored on `Principal`                                                 |
| **Authorization request `correlation_id`, `timestamp`, `request_schema_version`** | Correlation ID is created in the proxy, not in the policy input           |
| **Decision `decision_id`, `policy_version`, `correlation_id`**                    | B2 decision carries `allow` and `reason` only                             |
| **Audit `subject_hash`, `client_id`, `tool`, `resource_hash`, `policy_version`**  | B2 proxy audit records correlation, method, outcome, reason, and duration |

B2 may keep the narrower runtime models only if the audit record still cannot be replayed as a raw token or a banking payload, and if the missing fields are listed as open work. This review approves the section 4 fields as the target.

### **A4 shortcomings carried forward**

These are current facts, not claims that Gate B has already fixed them:

- The A4 MCP listener accepts the shared bootstrap token path used by the smoke task. There is no end-user identity and no OPA decision.
- Gateway-to-bank traffic is explicit plaintext HTTP to `bank-read.seir.internal`, authenticated by one shared service token.
- The bank adapter authorizes the service token and then reads any requested account the SELECT-only role can see.
- MCP ingress is limited to the smoke security group. Network placement is not client authentication.
- Service stdout includes httpx request lines with the internal URL, account id, and `limit`. Those lines are outside the audit schema.
- The Lab 03 internet-facing HTTP ALB and its unauthenticated account routes remain reachable from the configured allowlist. Gate B does not secure them.
- A4 private DNS and security groups do not provide transport encryption.

No production security claim is made for A4, B1, or the later classroom TLS package.

### **Migration from the A4 bootstrap secret**

1. B2 puts JWT and OPA checks in front of MCP and removes the shared secret from user access. The gateway-to-bank credential stays a separate service secret until the bank-audience identity is implemented.
2. B3 deploys the private TLS gateway. The A4 MCP service stays a bypass until its desired count is zero. Do not treat B3 as non-bypassable while that service is running.
3. B1 through B3 keep MCP off the public internet. A public HTTPS entry is out of scope for this review.
4. The A4 stack stays up for later gates. Combined Lab 03 and A4 cost remains about $0.20/hour.

### **B2 negative-test matrix**

| **Case**                                                                                         | Expected                                                                                           |
| ------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- |
| **Missing bearer token**                                                                         | 401                                                                                                |
| **Malformed token, bad signature, `alg=none`, or `HS256`**                                       | 401                                                                                                |
| **Wrong issuer**                                                                                 | 401                                                                                                |
| **Audience is the bank resource or any other resource**                                          | 401                                                                                                |
| **ID token**                                                                                     | 401                                                                                                |
| **Expired token, or `nbf` in the future beyond 30 seconds**                                      | 401                                                                                                |
| **JWKS unavailable**                                                                             | Fail closed                                                                                        |
| **Missing `banking:read`**                                                                       | 403 on tool list or tool call                                                                      |
| **Role absent, unknown, or only asserted in tool arguments or prompt text**                      | 403 or 400; prompt text is ignored                                                                 |
| **`account_id` absent from token `account_ids`, including 9999**                                 | 403 at the gateway                                                                                 |
| **Same out-of-scope account presented directly to the bank adapter with only the service token** | Must be denied once the adapter check exists; record the gap until then                            |
| **Unknown tool, including `transfer_funds`**                                                     | 400                                                                                                |
| **Extra tool arguments, including `role` or `sql`**                                              | 400                                                                                                |
| **JSON-RPC batch**                                                                               | 400                                                                                                |
| **GET or DELETE on `/mcp` in the B2 stateless proxy**                                            | 405                                                                                                |
| **OPA down, non-200, undefined, or malformed**                                                   | 503, never allow                                                                                   |
| **Client bearer token copied to the bank `Authorization` or service-token header**               | Bank call must not succeed as the user; test that the forwarded credential is not the client token |
| **Audit or application log line**                                                                | No raw JWT, service secret, balance, or display name                                               |

Positive control for the same matrix: a valid observer or investigator token for account 1001 can call `get_account_summary` and `get_transaction_history`.

### **Definition of done**

- [x] Identity and trust-boundary diagram reviewed. Section 2 matches the five identity planes in section 3. The diagram is a design view, not evidence that OIDC or OPA is running.
- [x] IdP integration and separate resource audiences selected. Instructor-managed issuer via `MCP_ISSUER` / `MCP_JWKS_URL`. MCP audience `https://mcp-auth.seir-b3.internal/mcp`. Bank audience `https://bank.seir-b3.internal/bank-read`.
- [x] Access token verification rules and discovery endpoints specified. RS256, pinned issuer and same-origin JWKS, 30-second skew, RFC 9728 metadata, RFC 8707 resource indicator.
- [x] Gateway-to-bank identity is distinct; token passthrough explicitly forbidden.
- [x] Account-level authorization is specified at both gateway and adapter. The adapter check is specified and is not yet implemented in the A4 or course B3 adapter.
- [x] Pydantic contracts and audit fields approved. Section 4 is the baseline. Course B2 gaps are listed above.
- [x] Known A4 shortcomings documented. No production-security claim is made.
- [x] B2 negative test matrix ready.

Evidence: [**`evidence/b1-architecture-review.txt`**](evidence/b1-architecture-review.txt).

---

## **11. Screenshots**

This image is a view of the gate's design document, not runtime output. Account IDs, the console identity, account-bearing ARNs, security group IDs and local paths are removed. See the [**Artifacts section of the Lab 04 README**](../README.md#artifacts) for how the images were made.

### **1. B1 definition of done and review record, document view. The course template leaves the boxes unchecked; the review record marks the gate reviewed**

![B1 definition of done and review record, document view. The course template leaves the boxes unchecked; the review record marks the gate reviewed](images/01-definition-of-done-and-review-record.png)
