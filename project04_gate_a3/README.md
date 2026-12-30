# **SEIR Foundations — M3 Project 04 Gate A3**

---

## **Correlated audit telemetry, safe denials and the MCP banking trust boundary**

Gate A3 **extends** Gate A2: the MCP stdio gateway calls only fixed private GET banking routes, and the bank read adapter queries PostgreSQL with a SELECT-only principal. No new tool permissions, no public network listener, no money movement.

### **What is new**

- `contracts/audit.py`: strict Pydantic audit event contract (`extra=forbid`) with allowlisted reason codes. No account number, raw request, bank payload, token, query string, or exception text is allowed in the audit schema.
- `gateway/backend.py`: unique UUID correlation ID for every request, forwarded to the bank adapter, validated inputs, safe dependency errors, redirect rejection, and structured allow/deny/error audit outcomes.
- `bank_read/app.py`: middleware validates the incoming UUID (only propagates when service token is valid), returns an `X-Correlation-ID` response header and audits the request outcome without its body. The service token is a *bootstrap classroom identity*, not per-user authorization.
- `tests/test_a3_audit.py`: contract, correlation, tamper, authorization and privacy tests.

### **Development setup**

```bash
cd gate_a3
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

Configure `.env` from `.env.example`, following Gate A2 documentation. Do not commit `.env`. Create and validate the DB SELECT-only role before beginning integration. Start the **private** banking adapter on loopback only for local exercises, and the MCP client over stdio. Run both with stdout reserved for protocol messages and audit logs routed to stderr through logging configuration in your runner.

### **Audit examples**

All emitted audit JSON events have these typed fields: `schema_version`, `event_id`, `timestamp`, `correlation_id`, `component`, `operation`, `outcome`, `reason_code`, `status_code`, `duration_ms`. A rejected tool input produces `INVALID_INPUT`; an upstream 403 produces `UNAUTHORIZED`; a database outage produces `DEPENDENCY_UNAVAILABLE`. Neither raw response bodies nor bearer tokens are logged.

**Security boundaries:**

- A3 does not replace Gate B OAuth/OIDC or OPA; token verification and user authorization are still outstanding.
- A3 does not give the MCP gateway PostgreSQL credentials or the ability to POST transfers.
- Do not mount the private bank read adapter on the legacy classroom HTTP ALB.
- A3 is validated locally. AWS private network deployment is Gate A4.
- Application logs can be forwarded to CloudWatch after adding appropriate stdout/stderr logging configuration to the ECS tasks.

### **Gate A3 Definition of Done**

1. Pydantic rejects unknown audit fields.
2. The gateway sends the same UUID that the bank read adapter returns.
3. Only an authenticated service header can supply a trusted correlation ID.
4. Backend 403/404/5xx failures are returned as safe errors without internal payloads.
5. Invalid tool inputs fail before HTTP calls.
6. Audit logs do not include tokens, raw account data, SQL, or URL query strings.
7. SELECT-only bank role and no financial write MCP tool are verified.
8. Instructor records results of full integration tests and any deviations.

### **Next: Gate A4**

Deploy the gateway and protected banking read adapter privately on ECS Fargate; implement HTTPS access and gate network exposure on completed Gate B identity/authorization controls.

---

## **Gate A3 completion record (T.I.Q.S., 2026-12-20)**

**Result: all 8 definition-of-done items met**, locally in Docker. No AWS was used.

### **How it was verified**

```bash
# 1. Unit tests (container, so no packages are needed on Windows)
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/src" -w /src -e PYTHONDONTWRITEBYTECODE=1 python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore -r requirements.txt && python -m pytest -q -p no:cacheprovider"

# 2. Live proof against a real PostgreSQL 16.16 Lab 03 ledger (disposable Compose project seir-p04-a3)
bash scripts/a3_live_proof.sh | tee evidence/a3-live-proof.txt
```

Student additions:

- `contracts/audit.py` configures the `seir.security.audit` logger at INFO, so a default process records events. `scripts/audit_runner.py` still starts the gateway or bank adapter and quiets noisy third-party loggers.
- `gateway/server.py` re-raises `BackendError` as MCP `ToolError`, so the client sees the safe reason code and correlation ID. MCP SDK v2 otherwise replaces that message with `Error executing tool ...`.
- `scripts/a3_live_proof.sh` and `scripts/a3_live_demo.py` run the correlated read, denial, outage and privacy checks, then remove the disposable stack. The retained `seir-m3-lab03_pgdata` volume is never touched.
- `tests/test_a3_safe_tool_errors.py` covers the safe tool-error conversion.

### **Definition of done**

| **#** | Item                                                                     | Evidence                                                                                                                                                                                          |
| ----- | ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **1** | Pydantic rejects unknown audit fields                                    | Unit test rejects `token=`; live scan rejects `account_id`. All 23 captured events validate as `AuditEvent` with exactly 10 fields                                                                |
| **2** | Gateway and bank adapter share one UUID                                  | Successful `get_account_summary` and `get_transaction_history` calls: response `correlation_id` equals the gateway `allow/OK` event and the bank `http_read` 200 event                            |
| **3** | Only an authenticated service header can supply a trusted correlation ID | Missing token or wrong token: supplied UUID ignored. Valid token plus canonical UUID: propagated. Non-canonical values replaced. A wrong gateway token made the bank log 403 under its own new ID |
| **4** | Backend 403/404/5xx become safe errors                                   | MCP client saw `[NOT_FOUND]`, `[UNAUTHORIZED]` and `[DEPENDENCY_UNAVAILABLE]` plus the correlation ID. No upstream body, URL, token or exception text                                             |
| **5** | Invalid tool inputs fail before HTTP                                     | `account_id=-5` and `limit=500` produced gateway `INVALID_INPUT` events, and the bank adapter logged no request                                                                                   |
| **6** | Audit logs hold no tokens, account data, SQL or query strings            | Privacy scan of all 23 events: no service token, cursor key, DB password, SQL, URL, query string, account name, balance or traceback                                                              |
| **7** | SELECT-only role and no write tool                                       | Real `UPDATE`, `INSERT` and `DELETE` as `seir_bank_reader` were permission denied. Gateway defines exactly two read tools                                                                         |
| **8** | Integration results recorded                                             | This record, [**`evidence/a3-live-proof.txt`**](evidence/a3-live-proof.txt) (**31 PASS, 0 FAIL**), and the two audit JSONL files                                                                  |

Unit tests: **19 passed** (MCP SDK 2.4.0). Ledger checksum was identical before and after the live run. Disposable stack `seir-p04-a3` was removed.

### **Deviations**

- **Audit logging was off in the course package.** Events were emitted, but nothing configured the logger, so a default run recorded nothing. `contracts/audit.py` now enables that logger. The live proof still starts both components through `scripts/audit_runner.py`.
- **Safe errors were hidden from the MCP client.** Without the `ToolError` conversion, the client only saw `Error executing tool ...` and could not quote the correlation ID.
- **Database outage timing.** With PostgreSQL stopped, the bank adapter took about 8 seconds to return 503, longer than the gateway's 3 second HTTP timeout. The gateway failed closed immediately with `DEPENDENCY_UNAVAILABLE`. The bank later recorded the same correlation ID with status 503. The proof waits for that later bank event before comparing IDs.
- **Upper-case UUIDs are accepted.** `parse_id` lower-cases the header, so a valid token plus an upper-case UUID is normalized and propagated. Braces, missing hyphens and non-UUID text are replaced.
- **No `.env.example`.** Same gap as Gate A2. The live proof generates the required settings for each run.

---

## **Screenshots**

These images come from local runs on the workstation. Account IDs, the console identity, account-bearing ARNs, security group IDs and local paths are removed. See the [**Artifacts section of the Lab 04 README**](../README.md#artifacts) for how the images were made.

### **1. Unit tests: 19 passed**

![Unit tests: 19 passed](images/01-unit-tests.png)

### **2. Baseline read-only role**

![Baseline read-only role](images/02-baseline-readonly-role.png)

### **3. Correlation IDs and safe denials**

![Correlation IDs and safe denials](images/03-correlation-and-safe-denials.png)

### **4. Outage handling and audit schema**

![Outage handling and audit schema](images/04-outage-and-audit-schema.png)
