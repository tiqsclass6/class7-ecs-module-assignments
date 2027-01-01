# **Gate B4 — Security Validation Report**

- Student: T.I.Q.S.
- Date (UTC): 2026-12-20
- Git commit / policy revision: working tree based on `4dd3104`; Gate B4 files are uncommitted. `policies/banking.rego` SHA-256 `cbc3edeb52d5b503c3b985a0392a90900f4afa3d4c0cd0c96debbb94039ab4e0`
- AWS account alias and Region (no secrets): Region `us-east-1`. Account id omitted.
- B3 ECS cluster and service identifiers: stack `seir-m3-project04-b3`; gateway task `seir-m3-project04-b3-auth:3`; bank task `seir-m3-project04-b3-bank:2`
- Synthetic scope / test authorization: Lab 03 synthetic ledger; classroom issuer client for account 1001; denial checks for account 9999 and role `compliance_reviewer`

---

## **Evidence summary**

| **Test ID** | Input category (no token/data) | Expected       | Observed                                                                                                                | Correlation ID                                                                            | Pass/Fail |
| ----------- | ------------------------------ | -------------- | ----------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- | --------- |
| **JWT-01**  | wrong audience                 | 401            | Live issuer token with the bank audience returned 401                                                                   | not required                                                                              | Pass      |
| **OPA-01**  | out-of-scope account           | 403            | Live token for account 9999 returned 403                                                                                | not required                                                                              | Pass      |
| **OPA-02**  | policy unavailable             | 503            | Controlled OPA listen-address change returned 503, then the gateway was restored                                        | not required                                                                              | Pass      |
| **NET-01**  | legacy A4 bypass               | runningCount=0 | A4 MCP desired/running 0; non-client task could not reach proxy 8000                                                    | not required                                                                              | Pass      |
| **TLS-01**  | invalid hostname or CA         | rejected       | Both hops rejected the public CA and the wrong hostname                                                                 | not required                                                                              | Pass      |
| **AUD-01**  | correlated event               | matched IDs    | Proxy response id matched the proxy audit record. Gateway and bank shared the tool id. The proxy id and tool id differ. | proxy `3ca6813a-204d-4082-a8ec-c98b595c8b6d`; tool `72782671-c199-4f31-8cc2-58b3f925ea16` | Pass      |

Local pytest mocks, OPA CLI 4/4, live issuer checks, AWS network checks, and TLS checks are recorded separately in `evidence/b4-live-proof.txt`. The local mock suite is not an AWS attestation.

---

## **Findings and remediation**

| **Finding** | Severity | Source                    | Affected control       | Sanitized evidence                                                                                          | Remediation                                                                                              | Owner   | Retest         |
| ----------- | -------- | ------------------------- | ---------------------- | ----------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- | ------- | -------------- |
| **B4-F1**   | Medium   | Live B3/B4 path           | Bank workload identity | Gateway still presents the shared `BANK_READ_TOKEN`                                                         | Replace the shared token with the B1 bank-audience workload token and check `account_ids` at the adapter | Student | Closed         |
| **B4-F2**   | Low      | CloudWatch audit          | Correlation            | Proxy id `3ca6813a-204d-4082-a8ec-c98b595c8b6d` differs from tool id `72782671-c199-4f31-8cc2-58b3f925ea16` | Propagate one correlation id from the proxy through the MCP tool to the bank adapter                     | Student | Closed         |
| **B4-F3**   | Medium   | TLS secret metadata       | Certificate lifetime   | CA and both server certificates expire 2026-12-27 21:40 GMT                                                 | Rotate the classroom TLS secret before expiry                                                            | Student | Closed         |
| **B4-F4**   | Medium   | Load balancer inventory   | Legacy exposure        | Lab 03 HTTP ALB remains                                                                                     | Retire or secure the Lab 03 ALB before an end-to-end Zero Trust claim                                    | Student | Ingress closed |
| **B4-F5**   | Low      | ECS versus CloudFormation | A4 cutover drift       | A4 MCP running count is 0; stack DesiredCount remains 1                                                     | Reconcile the A4 desired count before any A4 stack update                                                | Student | Closed         |

No bypass, unexpected authorization, direct MCP access, exposed token, or expired certificate was observed in this run. Ledger balances were not recorded.

## **Retest on 2026-12-21**

The original finding rows above stay as the 2026-12-20 observations. The retest column records the later result.

- B4-F1 closed. The running B3 gateway no longer injects `BANK_READ_TOKEN`. The bank accepted a workload token for account 1001 and rejected account 9999, an MCP token, a missing token, and the shared token. Proof correlation `cfac5b9f-e127-42f6-900f-b5c39bb84d4b`.
- B4-F2 closed. The same correlation id appeared on `mcp_auth_proxy`, `mcp_gateway`, and `bank_read`.
- B4-F3 closed. The classroom TLS secret was rotated. CA and leaf certificates now expire 2026-12-28 04:39:00 GMT. The proxy certificate expires 2026-12-28 04:39:01 GMT.
- B4-F4 is only partly closed. The Lab 03 HTTP ALB resource remains. Its security group has no ingress rules. A later Lab 03 stack update can restore that ingress. The 2026-12-20 teardown deleted the Lab 03 stack, which removed the ALB and closed B4-F4.
- B4-F5 closed. The A4 template `DesiredCount` is 0 for both services, and both services stayed 0/0.

## **Update on 2026-12-31**

- B4-F5 changed. The A4 template `DesiredCount` is now 1 for both services, so the first A4 verify shows 1 of 1 tasks running instead of `service not ready`. The 2026-12-21 retest line above, which says the template is 0, no longer holds. The B3 retirement step still scales the A4 MCP service to 0, which drifts from the template as before.
- `b4_verify_aws_readonly.sh` printed the inbound rules twice, because its egress query used `IpPermissions`. It now uses `IpPermissionsEgress`, and the egress rules differ from the inbound rules.

Reviewer approval is still blank. This retest is not instructor signoff. Evidence: [**`../project04_gate_b3/evidence/b3-open-items-retest.txt`**](../project04_gate_b3/evidence/b3-open-items-retest.txt).

---

## **Declarations**

- No real customer/account data or financial ledger writes used.
- No secrets, tokens, private keys or account balances included in submitted evidence.
- OPA CLI, live IdP integration, AWS network and TLS results separately distinguished from local mocks.
- Student attestation / date: T.I.Q.S., 2026-12-20
- Reviewer approval / date:
