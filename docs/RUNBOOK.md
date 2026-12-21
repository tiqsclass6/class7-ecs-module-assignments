# **Lab 03 Gate 01 Runbook — GnuCOBOL + FastAPI + local PostgreSQL (Windows / Git Bash)**

**Lab:** SEIR Foundations — Module 3, Lab 03, Gate 01
**Goal:** Run the COBOL/FastAPI service with a persistent PostgreSQL ledger. Post idempotent synthetic transfers, prove balances survive restarts, and see how `/health`, `/ready`, and `/db/ready` differ.
**AWS needed:** No. Everything runs locally in Docker. Zero cost.

> Commands are for **Windows with Git Bash** (the UCRT64 or Git for Windows shell). Every command in this runbook was run and verified on Windows 11 with Docker Desktop.

---

## **What you are building**

```text
curl → FastAPI :8080 → subprocess(GnuCOBOL)       (interest, loan, transfer eligibility)
                    └→ psycopg → PostgreSQL 16    (accounts, transfers, ledger_entries)
```

All data is synthetic. Do not enter real banking data, PII, or real credentials. The API is bound to `127.0.0.1` and the database is **not** published to your host.

---

## **Prerequisites — check these FIRST**

- [ ] **Docker Desktop** running with the Linux engine. Verify: `docker version` shows both Client and Server, and `docker compose version` works (Compose v2).
- [ ] **curl** available: `curl --version`.
- [ ] **Python 3.14** installed (only for the optional Step 2 tests): `py -3.14 --version`. Python 3.15 will not work with the pinned dependencies.
- [ ] Your Git Bash terminal is open in the Lab 03 gate01 folder (the folder with `Dockerfile`, `manifest/`, `env/`, and `docs/`).

---

## **Step 1 — Create your local password file (`env/.env`)**

Copy the template, then replace the placeholder with a random password:

```bash
cp env/.env.example env/.env
python -c "import secrets; print(secrets.token_hex(24))"
```

Open `env/.env` in a text editor and replace `CHANGE_THIS_to_a_long_random_password` with the value printed above. Keep the password in the form `POSTGRES_PASSWORD=<value>` and avoid characters that need URL escaping.

**Success check:** `grep -c CHANGE_THIS env/.env` prints `0`.

`env/.env` is listed in `.gitignore`. Never commit it. The password is for this local lab only. Gate 02 replaces this practice with AWS Secrets Manager.

### **Point Compose at the moved files (once per terminal)**

The Compose file is in `manifest/compose.yaml` and the password file is in `env/.env`. Set these two variables in **every** Git Bash window you use for this lab, including the second window for Steps 9 and 10:

```bash
export COMPOSE_FILE=manifest/compose.yaml
export COMPOSE_ENV_FILES=env/.env
```

Check them with `docker compose config --quiet`. It should print nothing and exit cleanly. Every `docker compose ...` command below depends on these variables.

---

## **Step 2 (optional but recommended) — Run the unit tests**

The tests cover the HTTP contract, the Lab 02 COBOL contract with the runner mocked, and the ledger money rules. They do **not** prove COBOL compiles. Step 3 does that.

The pinned `psycopg[binary]==3.2.9` has no Windows wheel for Python 3.14, so run the tests in the same Python 3.12 image the app uses. You need only Docker:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/src" -w /src -e PYTHONDONTWRITEBYTECODE=1 \
  python:3.12-slim-bookworm sh -c "pip install -q --no-cache-dir -r requirements-dev.txt && python -m pytest tests/ -v -p no:cacheprovider"
```

**Success check:** `12 passed` (one `DeprecationWarning` from the test client is normal).

---

## **Step 3 — Build and start the stack**

```bash
docker compose up --build -d
docker compose ps
```

The first build takes a few minutes. It compiles `cobol/finance.cbl` with GnuCOBOL inside the image.

**Success check:**

- `seir-m3-lab03-db-1` shows `Up ... (healthy)`
- `seir-m3-lab03-api-1` shows `Up`

If `db` is not healthy after a minute, run `docker compose logs --tail=80 db`.

Example from a completed run (deliverable 1):

![docker compose ps: db healthy, api up](images/01-docker-compose-ps.png)

Note: `001_schema.sql` runs only when the database volume is **empty**. If you change the SQL later, it will not re-run until you delete the volume (see Cleanup).

---

## **Step 4 — Check the API**

```bash
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/ready
curl -fsS http://127.0.0.1:8080/db/ready
curl -fsS http://127.0.0.1:8080/v1/accounts/1001
curl -fsS http://127.0.0.1:8080/v1/accounts/1002
```

Expected (exact):

```text
{"status":"healthy"}
{"status":"ready"}
{"status":"ready"}
{"account_id":1001,"display_name":"Synthetic Checking","currency":"USD","balance":"1000.00"}
{"account_id":1002,"display_name":"Synthetic Savings","currency":"USD","balance":"500.00"}
```

The API docs are at `http://127.0.0.1:8080/docs` in your browser.

Example from a completed run (Step 4, plus the Lab 02 COBOL interest endpoint still working):

![Step 4 API checks: health, ready, db/ready, both accounts and COBOL interest](images/06-api-checks.png)

---

## **Step 5 — Post a synthetic transfer**

Each new transfer needs a **new** UUID. Repeating the same UUID with the **same** payload is a safe replay that changes nothing. Generate a UUID with `python` (Windows does not have `python3`):

```bash
TRANSFER_ID="$(python -c 'import uuid; print(uuid.uuid4())')"
BODY="{\"transfer_id\":\"$TRANSFER_ID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"25.00\"}"

curl -fsS http://127.0.0.1:8080/v1/transfers -H 'Content-Type: application/json' -d "$BODY"
echo
curl -fsS http://127.0.0.1:8080/v1/transfers -H 'Content-Type: application/json' -d "$BODY"
echo
```

Expected: the first response has `"replayed":false`; the second, with the identical body, has `"replayed":true`. Your transfer ID will differ.

```text
{"transfer_id":"<your-uuid>","status":"POSTED","replayed":false,"amount":"25.00"}
{"transfer_id":"<your-uuid>","status":"POSTED","replayed":true,"amount":"25.00"}
```

Confirm the balances changed exactly once:

```bash
curl -fsS http://127.0.0.1:8080/v1/accounts/1001; echo
curl -fsS http://127.0.0.1:8080/v1/accounts/1002; echo
```

**Success check:** 1001 is `975.00` and 1002 is `525.00`. The total is still `1500.00`.

Example from a completed run (deliverable 5: one sample UUID with its replay response):

![Sample transfer: replayed false, then replayed true for the same UUID](images/04-sample-transfer-replay.png)

---

## **Step 6 — Automated verification**

```bash
bash scripts/verify.sh
```

Expected last line:

```text
PASS: COBOL interest, Postgres readiness, persisted transfer, replay idempotency and balance conservation
```

Each run posts one more synthetic transfer of `$1.25`, so balances move again. This is expected.

Example from a completed run (deliverable 2). It ran after the Step 5 transfer, so balances are `973.75 526.25` (975.00 − 1.25):

![verify.sh printing PASS](images/02-verify-sh-pass.png)

Windows note: `verify.sh` finds `python3` or falls back to `python`. The Windows fallback line was added to the lab script so it runs here.

---

## **Step 7 — Inspect the database**

```bash
docker compose exec -T db psql -U seir_app -d seir_lab03 -c \
  'SELECT account_id, balance_cents FROM accounts ORDER BY account_id;'

docker compose exec -T db psql -U seir_app -d seir_lab03 -c \
  'SELECT transfer_id, count(*) AS rows, sum(delta_cents) AS net FROM ledger_entries GROUP BY transfer_id ORDER BY transfer_id;'
```

**Success check:** every transfer has `rows = 2` and `net = 0`. Balances are stored as integer cents, so `97500` means `975.00`.

Example from a completed run (deliverable 3). The two transfers are the $25.00 sample and the $1.25 from `verify.sh`: `100000 - 2500 - 125 = 97375`, and the total is still `150000`:

![SQL: account balances in cents](images/03a-sql-accounts.png)
![SQL: each transfer has 2 ledger rows with net 0](images/03b-sql-ledger-net.png)

---

## **Step 8 — Prove persistence across an API restart**

```bash
docker compose restart api
sleep 5
curl -fsS http://127.0.0.1:8080/v1/accounts/1001; echo
```

**Success check:** the balance is the same as before the restart.

Example from a completed run:

![Step 8: balance 973.75 before and after restarting the api container](images/07-api-restart-persistence.png)

---

## **Step 9 — Negative exercises**

Run each one. Expected codes are in parentheses.

```bash
B=http://127.0.0.1:8080
new_id() { python -c 'import uuid; print(uuid.uuid4())'; }

# Overdraft (409) — no balance change
curl -s -o /dev/null -w "overdraft: %{http_code}\n" $B/v1/transfers -H 'Content-Type: application/json' \
  -d "{\"transfer_id\":\"$(new_id)\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"5000.00\"}"

# Bad amounts (422)
for amt in 1.001 0.00 -1.00 1e6; do
  curl -s -o /dev/null -w "amount $amt: %{http_code}\n" $B/v1/transfers -H 'Content-Type: application/json' \
    -d "{\"transfer_id\":\"$(new_id)\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"$amt\"}"
done

# Unknown account (404)
curl -s -o /dev/null -w "unknown account: %{http_code}\n" $B/v1/transfers -H 'Content-Type: application/json' \
  -d "{\"transfer_id\":\"$(new_id)\",\"from_account\":9999,\"to_account\":1002,\"amount\":\"1.00\"}"
curl -s -o /dev/null -w "unknown GET: %{http_code}\n" $B/v1/accounts/9999

# Reused UUID with a different amount (409)
ID="$(new_id)"
curl -s -o /dev/null $B/v1/transfers -H 'Content-Type: application/json' \
  -d "{\"transfer_id\":\"$ID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"2.00\"}"
curl -s -o /dev/null -w "reused id, new amount: %{http_code}\n" $B/v1/transfers -H 'Content-Type: application/json' \
  -d "{\"transfer_id\":\"$ID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"3.00\"}"
```

Expected codes: overdraft `409`; amounts `1.001`, `0.00`, `-1.00`, `1e6` each `422`; unknown account `404`; unknown GET `404`; reused id with a new amount `409`.

**Note:** the reused-ID block first posts a real `$2.00` transfer as setup. That is the expected behavior, so your balances will reflect it.

---

## **Step 10 — Database outage and recovery**

Stop **only** the database and see which health signals change:

```bash
docker compose stop db
sleep 3
curl -s -o /dev/null -w "health: %{http_code}\n" http://127.0.0.1:8080/health
curl -s -o /dev/null -w "ready: %{http_code}\n"  http://127.0.0.1:8080/ready
curl -s -o /dev/null -w "db/ready: %{http_code}\n" http://127.0.0.1:8080/db/ready
curl -s http://127.0.0.1:8080/db/ready; echo
```

Expected:

```text
health: 200
ready: 200
db/ready: 503
{"detail":"database unavailable"}
```

Then bring the database back:

```bash
docker compose start db

# Wait until the database reports healthy (it prints "starting" for a few seconds):
until [ "$(docker inspect -f '{{.State.Health.Status}}' seir-m3-lab03-db-1)" = healthy ]; do sleep 2; done

sleep 2
curl -fsS http://127.0.0.1:8080/db/ready; echo
```

Expected after recovery:

```text
{"status":"ready"}
```

**Success check:** `/health` stays `200` and `/db/ready` changes to `503` while the database is down. After `start db`, `/db/ready` returns `{"status":"ready"}` and the balances are still intact.

Why `/ready` stays `200` here: in this lab, `/ready` checks the COBOL backend only. `/db/ready` is the separate database check. Gate 02 needs both signals.

Example from a completed run (deliverable 4, Steps 9 and 10):

![Step 9 negative status codes and Step 10 database outage](images/05-status-codes-db-outage.png)

---

## **Deliverables**

| **#** | Deliverable                                                                                                                                      | Completed example                                                                                                                                                |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **1** | Screenshot of `docker compose ps` showing a healthy `db` and a running `api`                                                                     | [`images/01-docker-compose-ps.png`](images/01-docker-compose-ps.png)                                                                                             |
| **2** | Screenshot of `scripts/verify.sh` printing `PASS`                                                                                                | [`images/02-verify-sh-pass.png`](images/02-verify-sh-pass.png)                                                                                                   |
| **3** | Screenshot of the Step 7 SQL output (balances, and `rows = 2`, `net = 0` per transfer)                                                           | [`images/03a-sql-accounts.png`](images/03a-sql-accounts.png), [`images/03b-sql-ledger-net.png`](images/03b-sql-ledger-net.png)                                   |
| **4** | Screenshot of Step 9 and Step 10 status codes                                                                                                    | [`images/05-status-codes-db-outage.png`](images/05-status-codes-db-outage.png)                                                                                   |
| **5** | One sample transaction UUID (synthetic) with the replay response                                                                                 | [`images/04-sample-transfer-replay.png`](images/04-sample-transfer-replay.png), and the UUID in [`../deliverables/discussion.md`](../deliverables/discussion.md) |
| —     | Supporting screenshots: Step 4 API checks and Step 8 restart persistence                                                                         | [`images/06-api-checks.png`](images/06-api-checks.png), [`images/07-api-restart-persistence.png`](images/07-api-restart-persistence.png)                         |
| —     | Supporting screenshot: final ledger and volume deletion                                                                                          | [`images/08-final-ledger-and-cleanup.png`](images/08-final-ledger-and-cleanup.png)                                                                               |
| **6** | 5–10 sentences on atomicity, idempotency, and why the transfer uses row locks (see the README's "Why the transaction algorithm matters" section) | [`../deliverables/discussion.md`](../deliverables/discussion.md)                                                                                                 |
| —     | Full command transcript of the same run as the screenshots: unit tests, every step, final ledger totals and the final `down -v`                  | [`../deliverables/transcript.txt`](../deliverables/transcript.txt)                                                                                               |

To reproduce these captures, run `bash scripts/capture_run.sh` in Git Bash. It starts from an empty database, runs Steps 2–10, pauses at each screenshot with the file name in the window title, clears the screen first so your prompt (user name and folder) is never captured (after the script ends the window title shows your folder path again, so crop or black it out in any later capture), rewrites `deliverables/transcript.txt`, and deletes the volume at the end.

**Before you submit, check for sensitive data.** Screenshots and transcripts must not show your `env/.env` password, a `DATABASE_URL` with the password in it, your name, or local file paths. Don't screenshot `env/.env`, `docker compose config` (it prints the password in clear text) or `docker inspect` on the api container (its environment includes `DATABASE_URL`). To confirm the password isn't in any deliverable:

```bash
sed -n 's/^POSTGRES_PASSWORD=//p' env/.env | tr -d '\r\n' > /tmp/pw && \
  { grep -rlF -f /tmp/pw deliverables docs || echo 'CLEAN: password not found'; }; rm -f /tmp/pw
```

---

## **Troubleshooting**

| **Symptom**                                                             | Fix                                                                                                                                                      |
| ----------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`Cannot connect to the Docker daemon`**                               | Start Docker Desktop and wait until it finishes starting                                                                                                 |
| **`POSTGRES_PASSWORD ... Set POSTGRES_PASSWORD in .env`**               | You skipped Step 1, or `env/.env` is missing. Create it from `env/.env.example`, or re-run the `export COMPOSE_ENV_FILES=env/.env` line in this terminal |
| **`api` exits right after start**                                       | `docker compose logs --tail=80 api`. Usually a bad `DATABASE_URL` (password with special characters)                                                     |
| **`db` never becomes healthy**                                          | `docker compose logs --tail=80 db`. Remove the volume if the password changed after first boot (see Cleanup)                                             |
| **`python3: command not found`**                                        | Use `python` in this runbook. `verify.sh` already falls back to `python`                                                                                 |
| **`Bind for 127.0.0.1:8080 failed: port is already allocated`**         | Lab 02's container is still running. Stop it with `docker rm -f seir-lab02` (or `docker stop seir-lab02`), then rerun `docker compose up -d`             |
| **`pydantic-core` or `psycopg-binary==3.2.9` fails to install locally** | Use the Docker test command in Step 2 instead of a local venv                                                                                            |
| **`docker exec ... finance` shows `C:/Program Files/Git/...`**          | Only relevant to Lab 02. Prefix with `MSYS_NO_PATHCONV=1`                                                                                                |
| **HTTP 422 on POST**                                                    | Amounts must be nonnegative decimal strings with exactly two decimals (for example `"25.00"`, not `25` or `"1.5"`)                                       |
| **Balances look wrong after a re-run**                                  | Expected. `verify.sh` and Step 9's setup post real transfers each run. The total must still be `1500.00`                                                 |

---

## **Cleanup**

Stop containers and keep your data:

```bash
docker compose down
```

Permanently remove the database volume and all synthetic data. Do this **only** when you are finished with the lab:

```bash
docker compose down -v
```

`down -v` also makes the schema re-run on the next `up`, which is needed if you change `db/001_schema.sql`.

Example from a completed run: the final ledger just before cleanup, then `down -v` and proof that no lab volume is left (acceptance item "Volume deleted when lab is complete"). The third transfer is Step 9's $2.00 setup for the reused-ID test, so 973.75 − 2.00 = 971.75; every transfer still nets to 0 and the total is still `150000`. The window title was blacked out because it showed the local folder path:

![Final ledger with 3 transfers netting to 0, total 150000, then docker compose down -v and no lab volume left](images/08-final-ledger-and-cleanup.png)

Optional: remove the Lab 02 container and image if you no longer need them:

```bash
docker rm -f seir-lab02 seir-lab02-broken 2>/dev/null
docker rmi seir-cobol-lab02:gate01 2>/dev/null
```

`env/.env` stays on your machine and is ignored by git. Do not commit it.
