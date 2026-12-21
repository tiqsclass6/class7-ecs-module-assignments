# **SEIR Foundations — Module 3 / Lab 03 / Gate 01: Persistent Synthetic Ledger with GnuCOBOL, FastAPI, and Local PostgreSQL**

> Add a persistent PostgreSQL system of record to the Lab 02 COBOL service. Post idempotent synthetic transfers, prove that balances survive restarts, and see how `/health`, `/ready`, and `/db/ready` differ.

**![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Lab%2003%20Gate%2001-1F6FEB?style=for-the-badge)**
**![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)**
**![FastAPI](https://img.shields.io/badge/FastAPI-0.128.2-009688?style=for-the-badge&logo=fastapi&logoColor=white)**
**![GnuCOBOL](https://img.shields.io/badge/GnuCOBOL-calculations-005CA5?style=for-the-badge)**
**![Docker Compose](https://img.shields.io/badge/Docker-Compose%20v2-2496ED?style=for-the-badge&logo=docker&logoColor=white)**
**![Tests](https://img.shields.io/badge/tests-12%20passed-2EA043?style=for-the-badge)**
**![Cost](https://img.shields.io/badge/AWS%20cost-%240%20local%20only-2EA043?style=for-the-badge)**

---

## **Lab Overview**

**What the lab does.** In Lab 02, the COBOL service computed results without storing anything. Gate 01 adds a PostgreSQL ledger and a database-backed transfer API, `POST /v1/transfers`. The Lab 02 interest and loan endpoints are unchanged, and the new transfer API is separate from Lab 02's non-posting `/v1/transfer/validate`.

```text
                         localhost only
Client / curl /docs  ---> FastAPI container :8080
                              |        |
                      subprocess      psycopg3
                              |        |
                         GnuCOBOL   PostgreSQL 16
                        calculations  local Docker volume
                                      | accounts
                                      | transfers
                                      | ledger_entries
```

**Boundaries.**

- **Synthetic data only.** Do not enter real banking information, PII, or credentials.
- **Not production banking software.** There is no authentication, authorization, anti-fraud, regulatory ledger, or external payment. The API is bound to loopback for trusted local development only.
- **Who does what.** GnuCOBOL still performs the financial calculations. PostgreSQL is authoritative for balances and posts the synthetic transfer. COBOL does not post ledger entries.
- **Database not published.** PostgreSQL has no host port. Only FastAPI listens, on `127.0.0.1:8080`.
- **Volumes.** `docker compose down -v` destroys the local database volume. A plain `down` does not.

**Why the transaction algorithm matters.**

1. Insert one `transfers` row, using a unique `transfer_id` as the idempotency key.
2. On replay, check that the payload matches the original, and return the recorded outcome without changing balances.
3. Lock both account rows in ascending ID order with `SELECT ... FOR NO KEY UPDATE`. Plain `FOR UPDATE` would deadlock here: the `transfers` insert already holds foreign-key `KEY SHARE` locks on both accounts, and two concurrent transfers upgrading those locks to `FOR UPDATE` wait on each other. `NO KEY UPDATE` is compatible with `KEY SHARE` and still serializes the balance updates.
4. Reject insufficient funds without committing a transfer record.
5. Debit and credit the balances inside one database transaction.
6. Insert two balancing `ledger_entries`. Any exception rolls everything back.

Balances are integer cents, which avoids float rounding, and every SQL statement is parameterized. Row locking prevents a double spend under concurrent requests. This is educational correctness, not a complete ledger design: there is no account ownership check, reconciliation workflow, immutable storage policy, multi-currency control, or formal transaction authorization.

**Course source.** [**SEIR-Foundations `module3/seir_module3_lab03_gate01`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/seir_module3_lab03_gate01). The prior lab is [Module 3 / Lab 02](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/lesson2_cobol).

**Status.** Complete. The run started 2026-12-07T03:42:18Z on Windows 11 with Docker Desktop and Git Bash. All eleven acceptance items passed, and the lab volume was deleted at the end. No AWS resources were created.

**Next gates.** Gate 02 moves the ledger to private Amazon RDS with Secrets Manager. Gate 03 adds concurrency, failure injection, and recovery. Gate 04 adds read-only agent monitoring.

---

## **Requirements**

| **Tool**             | Used for                                                                                                                                                                             |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Docker Desktop**   | Linux engine with Docker Compose v2. Builds the image, compiles the COBOL, and runs PostgreSQL 16                                                                                    |
| **Git and Git Bash** | Every command in this gate                                                                                                                                                           |
| **curl**             | API checks and transfers                                                                                                                                                             |
| **Python 3**         | Generating the local password and transfer UUIDs. The unit tests ran in the `python:3.12-slim-bookworm` image, because `psycopg[binary]==3.2.9` has no Windows wheel for Python 3.14 |

No AWS account, AWS CLI, or Terraform is needed for Gate 01.

---

## **Project Structure**

This copy keeps the Compose file in `manifest/` and the password file in `env/`, so every terminal sets `COMPOSE_FILE` and `COMPOSE_ENV_FILES` first.

```text
seir_lab03_gate01/
├── app/
│   ├── main.py                  Lab 02 endpoints and COBOL invocation
│   └── ledger.py                Account reads, transfer posting, and database readiness
├── cobol/
│   └── finance.cbl              GnuCOBOL financial logic from Lab 02
├── db/
│   └── 001_schema.sql           Tables, constraints, and synthetic seed accounts
├── deliverables/
│   ├── discussion.md            Atomicity, idempotency, and locking discussion
│   └── transcript.txt           Full command transcript of the captured run
├── docs/
│   ├── RUNBOOK.md               Windows / Git Bash checklist with expected output
│   └── images/                  Deliverable screenshots
├── env/
│   ├── .env.example             Password template
│   └── .env                     Local password (gitignored, never committed)
├── manifest/
│   └── compose.yaml             Private database network and loopback API
├── scripts/
│   ├── verify.sh                API smoke and invariant check; posts $1.25 each run
│   └── capture_run.sh           Reproduces the screenshot run from an empty database
├── tests/
│   ├── test_api.py              HTTP contract tests with COBOL mocked
│   └── test_ledger.py           Ledger money rules
├── Dockerfile                   Multi-stage COBOL compile and Python app
├── README.md                    This file
├── requirements.txt
└── requirements-dev.txt
```

---

## **Steps Used to Complete This Lab**

The full checklist with expected output and screenshots at each step is in [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

1. **Create the local password file.** Replace the placeholder with a random value. `grep -c CHANGE_THIS env/.env` must print `0`. Gate 02 replaces this practice with AWS Secrets Manager.

   ```bash
   cp env/.env.example env/.env
   python -c "import secrets; print(secrets.token_hex(24))"
   ```

2. **Point Compose at the moved files.** Do this in every Git Bash window. `docker compose config --quiet` should print nothing.

   ```bash
   export COMPOSE_FILE=manifest/compose.yaml
   export COMPOSE_ENV_FILES=env/.env
   ```

3. **Run the unit tests.** They cover the HTTP contract, the Lab 02 COBOL contract with the runner mocked, and the ledger money rules. Result: `12 passed, 1 warning`.

   ```bash
   MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/src" -w /src -e PYTHONDONTWRITEBYTECODE=1 \
     python:3.12-slim-bookworm sh -c "pip install -q --no-cache-dir -r requirements-dev.txt && python -m pytest tests/ -v -p no:cacheprovider"
   ```

4. **Build and start the stack.** Result: `seir-m3-lab03-db-1` is `Up (healthy)` and `seir-m3-lab03-api-1` is `Up`. `001_schema.sql` runs only when the database volume is empty.

   ```bash
   docker compose up --build -d
   docker compose ps
   ```

5. **Check the API.** Result: account 1001 is `1000.00` and account 1002 is `500.00`. OpenAPI docs are at `http://127.0.0.1:8080/docs`.

   ```bash
   curl -fsS http://127.0.0.1:8080/health
   curl -fsS http://127.0.0.1:8080/ready
   curl -fsS http://127.0.0.1:8080/db/ready
   curl -fsS http://127.0.0.1:8080/v1/accounts/1001
   curl -fsS http://127.0.0.1:8080/v1/accounts/1002
   ```

6. **Post a synthetic transfer, then replay it.** Use a new UUID for each new transfer. Result: 1001 at `975.00`, 1002 at `525.00`, total `1500.00`. The identical repeat returned `replayed:true` and changed nothing.

   ```bash
   TRANSFER_ID="$(python -c 'import uuid; print(uuid.uuid4())')"
   curl -fsS http://127.0.0.1:8080/v1/transfers \
     -H 'Content-Type: application/json' \
     -d "{\"transfer_id\":\"$TRANSFER_ID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"25.00\"}"
   ```

7. **Run the automated verification.** It checks COBOL readiness and interest, database readiness, a new transfer, idempotent replay, and balance conservation. Each run posts another $1.25. Result: `PASS: COBOL interest, Postgres readiness, persisted transfer, replay idempotency and balance conservation`.

   ```bash
   bash scripts/verify.sh
   ```

8. **Inspect the database.** Each completed transfer has exactly two ledger entries, and its `net` is zero.

   ```bash
   docker compose exec -T db psql -U seir_app -d seir_lab03 -c \
     'SELECT account_id, balance_cents FROM accounts ORDER BY account_id;'
   docker compose exec -T db psql -U seir_app -d seir_lab03 -c \
     'SELECT transfer_id, count(*) AS rows, sum(delta_cents) AS net FROM ledger_entries GROUP BY transfer_id ORDER BY transfer_id;'
   ```

9. **Prove persistence across an API restart.** The posted balance was unchanged after the restart.

   ```bash
   docker compose restart api
   curl -fsS http://127.0.0.1:8080/v1/accounts/1001
   ```

10. **Run the negative exercises.** Results: an overdraft returned 409 with no balance change, a reused UUID with a different amount returned 409, amounts such as `1.001`, negative, scientific notation, or zero returned 422, and an unknown account returned 404.

11. **Stop only the database.** Result: `/health` 200, `/ready` 200, `/db/ready` 503 with `{"detail":"database unavailable"}`. After `docker compose start db`, `/db/ready` returned `{"status":"ready"}` and the balances were intact. `/ready` stays 200 because it checks COBOL only.

    ```bash
    docker compose stop db
    curl -s -o /dev/null -w "db/ready: %{http_code}\n" http://127.0.0.1:8080/db/ready
    docker compose start db
    ```

12. **Write the discussion and check for leaks.** [`deliverables/discussion.md`](deliverables/discussion.md) covers atomicity, idempotency, and row locks. The runbook's password check confirmed the `env/.env` password does not appear in `deliverables/` or `docs/`.

---

## **Artifacts**

### **Acceptance checklist**

| **Acceptance item**                                                  | Result                           |
| -------------------------------------------------------------------- | -------------------------------- |
| **`docker compose ps` shows a healthy database and a running API**   | Passed                           |
| **Lab 02 `/ready` and `/v1/interest` still work through real COBOL** | Passed                           |
| **Accounts 1001 and 1002 return synthetic balances**                 | Passed                           |
| **A $25 transfer changes balances exactly once**                     | Passed                           |
| **Replaying a UUID does not change balances**                        | Passed, `replayed:true`          |
| **Reusing a UUID with a changed payload returns 409**                | Passed                           |
| **Insufficient funds returns 409 with no partial posting**           | Passed                           |
| **Each posted transfer has 2 ledger entries summing to 0**           | Passed                           |
| **An API restart preserves balances**                                | Passed                           |
| **Database unavailable changes `/db/ready` to 503**                  | Passed                           |
| **Volume deleted when the lab is complete**                          | Passed, `docker compose down -v` |

### **Deliverables**

| **#** | Deliverable                                          | File                                                                                                                       |
| ----- | ---------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| **1** | `docker compose ps`, healthy `db` and running `api`  | [`01-docker-compose-ps.png`](docs/images/01-docker-compose-ps.png)                                                         |
| **2** | `scripts/verify.sh` printing `PASS`                  | [`02-verify-sh-pass.png`](docs/images/02-verify-sh-pass.png)                                                               |
| **3** | SQL balances, and `rows = 2`, `net = 0` per transfer | [`03a-sql-accounts.png`](docs/images/03a-sql-accounts.png), [`03b-sql-ledger-net.png`](docs/images/03b-sql-ledger-net.png) |
| **4** | Negative status codes and the database outage        | [`05-status-codes-db-outage.png`](docs/images/05-status-codes-db-outage.png)                                               |
| **5** | Sample synthetic transaction UUID with its replay    | [`04-sample-transfer-replay.png`](docs/images/04-sample-transfer-replay.png). UUID `66c8ec96-a5cb-4b35-a56b-23c99c655884`  |
| **6** | Atomicity, idempotency, and locking discussion       | [`deliverables/discussion.md`](deliverables/discussion.md)                                                                 |
| **—** | Full command transcript                              | [`deliverables/transcript.txt`](deliverables/transcript.txt)                                                               |

### **Screenshots**

#### **01: `docker compose ps`**

![docker compose ps: db healthy, api up](docs/images/01-docker-compose-ps.png)

#### **02: `verify.sh` PASS**

Balances are `973.75` and `526.25` because this ran after the Step 6 transfer.

![verify.sh printing PASS](docs/images/02-verify-sh-pass.png)

#### **03a: Account balances**

![SQL output of account balances](docs/images/03a-sql-accounts.png)

#### **03b: Ledger entries per transfer**

![SQL output with 2 rows and net 0 for each transfer](docs/images/03b-sql-ledger-net.png)

#### **04: Sample transfer and replay**

![Transfer response with replayed false, then the identical request with replayed true](docs/images/04-sample-transfer-replay.png)

#### **05: Negative status codes and database outage**

![Negative-exercise status codes 409, 422, and 404, then db/ready 503 during the database outage and ready after recovery](docs/images/05-status-codes-db-outage.png)

#### **06: API checks**

![health, ready, db/ready, and both account balances](docs/images/06-api-checks.png)

#### **07: Persistence across an API restart**

![Account balance unchanged after docker compose restart api](docs/images/07-api-restart-persistence.png)

#### **08: Final ledger and cleanup**

The third transfer is the $2.00 setup for the reused-ID test, so 973.75 − 2.00 = 971.75. Every transfer still nets to 0, and the total is still `150000` cents.

![Final ledger with 3 transfers netting to 0, total 150000, then docker compose down -v and no lab volume left](docs/images/08-final-ledger-and-cleanup.png)

---

## **Teardown**

Gate 01 is local only.

1. **Stop the containers and keep the data** while you still need the lab.

   ```bash
   docker compose down
   ```

2. **Delete the database volume** when the lab is finished. This permanently removes the synthetic data, and it also makes the schema run again on the next `up`. This was done at the end of the captured run.

   ```bash
   docker compose down -v
   ```

3. **Remove the Lab 02 container and image (optional).**

   ```bash
   docker rm -f seir-lab02 seir-lab02-broken 2>/dev/null
   docker rmi seir-cobol-lab02:gate01 2>/dev/null
   ```

`env/.env` stays on the machine and is ignored by git.

---

## **Lessons Learned**

**a. Relevance to the customer.**

- **Money is never half moved.** The debit, credit, and both ledger entries commit together or not at all, and every transfer nets to zero.
- **Retries are safe.** A client that times out can resend the same transfer UUID and get the original result instead of a second posting.
- **Health signals need to be specific.** With the database down, `/health` and `/ready` were still 200 while `/db/ready` was 503. A single health endpoint would have hidden the outage or the cause.
- **Data outlives containers.** Restarting the API did not change any balance, because the ledger lives in a volume, not in the container.

**b. Struggles.**

- **Windows wheels.** The pinned `psycopg[binary]==3.2.9` has no Windows wheel for Python 3.14, so the tests ran inside the `python:3.12-slim-bookworm` image instead of a local venv.
- **Moved Compose files.** Keeping `compose.yaml` in `manifest/` and `.env` in `env/` meant every terminal needed `COMPOSE_FILE` and `COMPOSE_ENV_FILES`. A second window without them failed with a missing `POSTGRES_PASSWORD`.
- **Port 8080.** The Lab 02 container still owned the port and had to be removed first.
- **`verify.sh` on Windows.** The script looks for `python3`, so a fallback to `python` was added.
- **Keeping the password out of the evidence.** `docker compose config` and `docker inspect` on the API container print the password, so they were never screenshotted, and a `grep` check confirmed the deliverables were clean.

**c. Teardown and savings.** This gate ran entirely on the local machine, so it cost $0 in AWS. Teardown was `docker compose down -v`, which removed the containers and the synthetic database volume. The only care needed was not to run `down -v` until the evidence was captured, because it deletes the ledger permanently.

---

## **References**

### **Documentation**

- [**PostgreSQL explicit locking: row-level locks**](https://www.postgresql.org/docs/16/explicit-locking.html#LOCKING-ROWS): why `FOR NO KEY UPDATE` avoids the deadlock with `KEY SHARE`.
- [**PostgreSQL transactions**](https://www.postgresql.org/docs/16/tutorial-transactions.html)
- [**PostgreSQL Docker image initialization scripts**](https://hub.docker.com/_/postgres): `docker-entrypoint-initdb.d` runs only on an empty data directory.
- [**Psycopg 3**](https://www.psycopg.org/psycopg3/docs/)
- [**Docker Compose environment variables**](https://docs.docker.com/compose/how-tos/environment-variables/)
- [**FastAPI**](https://fastapi.tiangolo.com/)

### **GitHub repositories**

- [**BalericaAI/SEIR-Foundations `module3/seir_module3_lab03_gate01`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/seir_module3_lab03_gate01): course starter package.

---

## **Troubleshooting**

### **a. Programs that failed during the lab**

| **Symptom**                                                             | Cause and fix                                                                                                      |
| ----------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| **`POSTGRES_PASSWORD ... Set POSTGRES_PASSWORD in .env`**               | `env/.env` is missing, or this terminal lacks `export COMPOSE_ENV_FILES=env/.env`                                  |
| **`Bind for 127.0.0.1:8080 failed: port is already allocated`**         | The Lab 02 container is still running. Run `docker rm -f seir-lab02`, then `docker compose up -d` again            |
| **`pydantic-core` or `psycopg-binary==3.2.9` fails to install locally** | Run the tests in the Docker command from Step 3 instead of a local venv                                            |
| **`python3: command not found`**                                        | Use `python`. `verify.sh` already falls back to it                                                                 |
| **`api` exits right after start**                                       | Run `docker compose logs --tail=80 api`. Usually a bad `DATABASE_URL` caused by special characters in the password |
| **`db` never becomes healthy**                                          | Run `docker compose logs --tail=80 db`. If the password changed after the first boot, remove the volume            |
| **`Cannot connect to the Docker daemon`**                               | Start Docker Desktop and wait until it finishes starting                                                           |

### **b. Misconfiguration and version differences**

- **Schema changes do not apply.** `001_schema.sql` runs only on an empty volume. Run `docker compose down -v` to apply a changed schema.
- **HTTP 422 on POST.** Amounts must be nonnegative decimal strings with two decimals, such as `"25.00"`, not `25` or `"1.5"`.
- **Balances look different after a rerun.** Expected. `verify.sh` and the Step 10 setup post real transfers. The total must still be `1500.00`.
- **`docker exec ... finance` shows `C:/Program Files/Git/...`.** That is the Lab 02 Git Bash path issue. Prefix with `MSYS_NO_PATHCONV=1`.

### **c. Commands used to troubleshoot**

| **Purpose**                      | Command                                                                                                                                                  |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Compose files resolve**        | `docker compose config --quiet`                                                                                                                          |
| **Container status**             | `docker compose ps`                                                                                                                                      |
| **Database and API logs**        | `docker compose logs --tail=80 db` and `docker compose logs --tail=80 api`                                                                               |
| **Wait for a healthy database**  | `docker inspect -f '{{.State.Health.Status}}' seir-m3-lab03-db-1`                                                                                        |
| **Ledger integrity**             | `docker compose exec -T db psql -U seir_app -d seir_lab03 -c 'SELECT transfer_id, count(*), sum(delta_cents) FROM ledger_entries GROUP BY transfer_id;'` |
| **Password not in the evidence** | The `grep -rlF` check in the runbook Deliverables section                                                                                                |

---

## **Author and Contributors**

| **Role**           | **Name**                                          |
| ------------------ | ------------------------------------------------- |
| **Author**         | T.I.Q.S.                                          |
| **Group Leader**   | John Sweeney                                      |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack          |
| **Cloud Platform** | Local Docker (AWS starts in Gate 02)              |
| **Lab**            | Module 3 / Lab 03 / Gate 01                       |
| **Project**        | Persistent synthetic ledger with local PostgreSQL |
| **Version**        | 1.0                                               |
| **Last Updated**   | December 20, 2026                                 |

**Contributors:**

- **T.I.Q.S.:** local run, verification, screenshots, discussion, transcript, and this record.
- **SEIR Foundations instructors:** lab design, starter package, and acceptance criteria.
