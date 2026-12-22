# **SEIR Foundations / Module 3 / Project 04 / Gate A2**

---

## **Scope: two MCP tools and a dedicated private banking read adapter**

**Option A:** MCP client -> MCPServer (stdio) -> Pydantic v2 -> authenticated private FastAPI read adapter -> PostgreSQL.

This package is an **additive implementation**, not an edit/replacement of Lab 03's existing FastAPI or transfer service. Existing data must stay intact. There is **no network-exposed MCP server in Gate A2**. The stdio gateway is for local instructor-controlled MCP client testing only. The separate banking-read adapter is intended for private network deployment in Gate A4; do not attach it to the public Lab 03 ALB.

### **Why a separate adapter instead of attaching to existing FastAPI?**

Existing Lab 03 `GET /v1/accounts/...` has no application authentication and shares an ALB with the transfer endpoint. A new dedicated private FastAPI adapter with SELECT-only database credentials avoids accidentally expanding that public attack surface. It remains the banking service's read-only API, not a DB connection owned by MCP.

---

## **Files**

- `gateway/server.py`: MCP SDK v2 `MCPServer` with exactly two read-only tools and stdio transport.
- `gateway/backend.py`: fixed-path Banking API HTTP client with service token and TLS-or-loopback enforcement.
- `contracts/models.py`: Pydantic v2 request, response and evidence envelope contracts.
- `bank_read/app.py`: private HTTP banking read API with authenticated fixed GET endpoints.
- `bank_read/cursor.py`: HMAC-protected keyset paging cursor, scoped to account.
- `bank_read/sql/grant_readonly.sql`: provisioning template for an isolated SELECT-only database role.
- `tests/`: contract, gateway isolation and adapter-auth tests.

---

## **Prerequisites**

Python 3.11+, Lab 03 synthetic database initialized. Install from project root:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

For a real local synthetic ledger test, create a **non-master** database role via instructor-controlled SQL and assign its password through secure secret handling. Never grant write permissions. Copy `.env.example` to `.env`, fill secure values and explicitly export them. The initial example strings are not valid secrets.

Start *only the private banking adapter* on loopback for development:

```bash
uvicorn bank_read.app:app --host 127.0.0.1 --port 8765
```

Then, from a different terminal with the same configured environment variables, start the MCP server over stdio:

```bash
python -m gateway.server
```

`stdio` is a protocol transport, not a terminal menu. Use an MCP-compatible client/Inspector configured to launch `python -m gateway.server` and supply the environment variables via its secure environment configuration. Don't type MCP JSON by hand into this process. Tool discovery should return exactly `get_account_summary` and `get_transaction_history`.

For a quick HTTP read adapter smoke test (local only, synthetic account 1001):

```bash
curl -fsS -H "X-Internal-Service-Token: $BANK_READ_TOKEN" \
  http://127.0.0.1:8765/internal/v1/accounts/1001
```

### **Limits and security**

- No tools for transfer submission, mutations, arbitrary SQL, or URL fetch.
- MCP gateway contains no database credentials and never connects to TCP/5432.
- Read adapter uses a separate PostgreSQL role with SELECT only and fixed parameterized SQL.
- Bootstrap service token is **NOT** user-level authorization. The read adapter assumes only explicitly instructor-authorized synthetic account access. Do not use with real accounts, tenants, PII, or external users.
- For A4 use **private network** routes plus authenticated TLS and runtime secrets, or continue local-only. ECS task definitions, internal ALB/Service Connect, security groups, certificates and deployment steps are not delivered by A2.
- Gate B adds validated OAuth/OIDC user tokens, per-account authorization and OPA. Until then there is no public MCP access.
- No direct DB access from MCP; no sharing Lab 03 master account credentials.
- Audit correlation IDs are passed to the bank adapter; Gate A3 will expand audit schema and propagation.
- MCP SDK uses `MCPServer` in v2; legacy v1 calls it `FastMCP`. Pin SDK major version for reproducibility.

### **Definition of done**

1. Test suite passes in a suitably equipped environment.
2. MCP tool list contains only two permitted reads.
3. Requests with invalid identifiers, limits, extra fields or malformed cursors fail.
4. Missing/invalid backend service token gets 403; missing backend configuration fails closed.
5. MCP cannot mutate RDS or invoke banking transfer endpoints.
6. Independent DB role has SELECT-only grants; actual DB proof required before deployment.
7. Demonstrate account and history reads against synthetic seeded records, with no ledger mutation.

**Validation note:** Tests in this package use mocks and FastAPI TestClient; PostgreSQL integration and MCP client end-to-end tests require local environment installation and services. This is not an AWS deployment package.

---

## **Gate A2 completion record (T.I.Q.S., 2026-12-20)**

**Result: all 7 definition-of-done items met**, locally in Docker. No AWS was used.

### **How it was verified**

```bash
# 1. Unit tests (container, so no packages are needed on Windows)
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/src" -w /src -e PYTHONDONTWRITEBYTECODE=1 python:3.12-slim-bookworm \
  sh -c "pip install -q --root-user-action=ignore -r requirements.txt && python -m pytest -q -p no:cacheprovider"

# 2. Live proof against a real PostgreSQL 16.16 Lab 03 ledger (disposable Compose project seir-p04-a2)
bash scripts/a2_live_proof.sh | tee evidence/a2-live-proof.txt
```

`scripts/a2_live_proof.sh` and `scripts/a2_live_demo.py` are student additions:

- **Stack:** they start a throwaway Lab 03 stack and post 6 transfers through the real Lab 03 API.
- **Role:** they apply `grant_readonly.sql` and give the role a random password that is never printed.
- **Test:** they run the adapter and a real MCP stdio client.
- **Cleanup:** they remove the stack on exit. The retained `seir-m3-lab03_pgdata` volume is never touched.

### **Definition of done 2**

| **#** | Item                                                                   | Evidence                                                                                                                                                                                                                                       |
| ----- | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **1** | Test suite passes                                                      | **10 passed** (MCP SDK 2.4.0, FastAPI 0.168, Pydantic 2.14)                                                                                                                                                                                    |
| **2** | MCP tool list contains only the two reads                              | Real MCP client `tools/list`: `get_account_summary`, `get_transaction_history`; an unknown `submit_transfer` call returns `Unknown tool`                                                                                                       |
| **3** | Invalid identifiers, limits, extra fields or malformed cursors fail    | Over MCP: negative account, text with SQL, limit 500 and forged cursor are all `isError=True`. On the adapter: account 0 and limit 51 return 422, a tampered cursor returns 422, and a cursor issued for 1001 and replayed on 1002 returns 422 |
| **4** | Missing or invalid service token gets 403; missing config fails closed | No token: 403; wrong token: 403. Unit tests cover the missing DSN (503) and the short or missing token                                                                                                                                         |
| **5** | MCP cannot mutate RDS or call transfer endpoints                       | No write tool exists; the adapter has no POST route (404) and no docs or OpenAPI (404); the gateway has no DB credentials                                                                                                                      |
| **6** | Independent DB role is SELECT-only, with real DB proof                 | `seir_bank_reader`: SELECT on `accounts` and `transfers` only. Real `UPDATE`, `INSERT`, `DELETE`, `SELECT ledger_entries` and `CREATE TABLE` are all **permission denied**. Not superuser, no createrole, no createdb                          |
| **7** | Account and history reads against seeded data, with no ledger mutation | Both tools return synthetic balances (997.50 and 502.50) and paged history with no overlap between pages. The ledger checksum is **identical** before and after                                                                                |

Full output: [**`evidence/a2-live-proof.txt`**](evidence/a2-live-proof.txt), with **23 PASS and 0 FAIL**.

### **Notes on the course package**

- **No `.env.example`:** the README tells you to copy `.env.example`, but the package doesn't include one. The settings are `BANK_READ_DSN`, `BANK_READ_TOKEN` (32+ characters), `CURSOR_SIGNING_KEY` (32+ characters) and `BANK_READ_BASE_URL` (HTTPS, or `http://127.0.0.1`). The live-proof script generates them for each run.
- **MCP SDK v2 field names:** v2 renamed tool-result fields to snake_case (`structured_content`, `is_error`). Clients written for v1 (`structuredContent`, `isError`) fail.
- **Gateway URL rule:** the gateway accepts only HTTPS or loopback URLs for the bank adapter, so the live proof runs the adapter and the gateway in the same container on `127.0.0.1`.
- **What the reader role can't see:** `grant_readonly.sql` grants nothing on `ledger_entries`. The history tool reads `transfers` only, so ledger integrity checks (a Phase 2 tool in A1) would need a separate, reviewed grant.

---

## **Screenshots**

These images come from local runs on the workstation. Account IDs, the console identity, account-bearing ARNs, security group IDs and local paths are removed. See the [**Artifacts section of the Lab 04 README**](../README.md#artifacts) for how the images were made.

### **1. Unit tests: 10 passed**

![Unit tests: 10 passed](images/01-unit-tests.png)

### **2. Seed data and ledger checksum**

![Seed data and ledger checksum](images/02-seed-and-checksum.png)

### **3. Read-only role denied**

![Read-only role denied](images/03-readonly-role-denied.png)

### **4. Adapter authentication and tool list**

![Adapter authentication and tool list](images/04-adapter-auth-and-tools.png)

### **5. MCP tool calls**

![MCP tool calls](images/05-mcp-tool-calls.png)

### **6. Invalid arguments rejected, ledger unchanged**

![Invalid arguments rejected, ledger unchanged](images/06-invalid-args-ledger-unchanged.png)
