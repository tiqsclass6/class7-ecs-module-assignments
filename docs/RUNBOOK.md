# **Lab 03 Gate 04 Runbook — Read-only LangGraph monitoring agents (Windows / Git Bash)**

**Lab:** SEIR Foundations — Module 3, Lab 03, Gate 04
**Goal:** Run a three-agent LangGraph workflow (`EvidenceCollector → AnomalyAnalyst → GuardianSupervisor`) against the synthetic ledger with a dedicated **SELECT-only** database login, trigger the anomaly rules with real synthetic transfers, and prove the monitor can never write or act.
**AWS needed:** none. Gate 04 is local only and costs nothing (the AWS monitor task is an instructor extension).
**Verified:** run end to end twice on 2026-12-07 (the second time with `scripts/capture_run.sh` for the screenshots shown at each step) in Git Bash on Windows 11 with Docker Desktop, about 4 minutes after the image was built. Example output below is from that run; the completed report is [`../evidence/MONITORING_REPORT.md`](../evidence/MONITORING_REPORT.md) and the all-gates checklist is [`../evidence/FINAL_ALL_GATES_CHECKLIST.md`](../evidence/FINAL_ALL_GATES_CHECKLIST.md). The lab scripts were run exactly as shown; the snippets in Steps 6, 8 and 9 do the same checks as that run, as copy-paste steps.

---

## **Prerequisites — check these FIRST**

| **Need**                                 | Check                                                               |
| ---------------------------------------- | ------------------------------------------------------------------- |
| **Lab 03 Gates 01–03 done**              | —                                                                   |
| **Docker Desktop running**               | `docker info --format '{{.OSType}}'` → `linux`                      |
| **Python 3 in Git Bash**                 | `python3 --version` (only used for UUIDs and pretty-printing JSON)  |
| **Port 8080 free**                       | `docker ps --format '{{.Names}} {{.Ports}}' \| grep 8080` → nothing |
| **No leftover volume from another gate** | `docker volume ls --filter name=seir-m3-lab03` → see below          |

> **Shared volume:** Gates 01, 03 and 04 all use the Compose project `seir-m3-lab03` and therefore the same volume `seir-m3-lab03_pgdata`. PostgreSQL only reads `POSTGRES_PASSWORD` when the volume is **first created**, so a volume left by another gate rejects this gate's new password (`/db/ready` 503, `password authentication failed`). It also carries old transfers that make the first scan noisy. With instructor approval, delete it from the gate folder that created it: `docker compose down -v`. The verified run started from a fresh volume.

---

## **Step 0 — Open Git Bash in the gate folder**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab03_gate04
mkdir -p evidence
```

---

## **Step 1 — Two random passwords in `.env`**

The app login and the monitor login get **different** passwords (alphanumeric, so the DSN needs no URL-encoding; the monitor's must be ≥ 16 characters):

```bash
[ -f .env ] || { umask 077; python3 -c "import secrets
print('POSTGRES_PASSWORD=' + secrets.token_hex(24))
print('MONITOR_PASSWORD=' + secrets.token_hex(24))" > .env; }
grep -c CHANGE_THIS .env      # must print 0
grep -x '.env' .gitignore     # must print .env — never commit it
```

---

## **Step 2 — Preflight: start the stack and verify Gates 01–03**

```bash
docker compose up --build -d
docker compose ps
bash scripts/verify.sh 2>&1 | tee evidence/01-preflight.txt
```

**Success check:** `db` `(healthy)`, `api` `Up` on `127.0.0.1:8080`, and `PASS: COBOL interest, Postgres readiness, ...` (balances 998.75 / 501.25).

![docker compose ps and verify.sh PASS](images/01-compose-ps-and-verify.png)

---

## **Step 3 — Prove the monitor fails closed (before provisioning)**

Run the scan **before** the monitor login exists. It must refuse to run, not fall back to the app login:

```bash
bash scripts/gate04_scan_local.sh 2>&1 | tail -1 | tee evidence/02-fail-closed-before-provisioning.txt
docker compose logs db --no-log-prefix | grep -m2 seir_monitor | tee -a evidence/02-fail-closed-before-provisioning.txt
```

**Success check:**

```text
{"event": "monitor_failure", "exception_type": "OperationalError", "detail": "Monitoring failed closed; ..."}
FATAL:  password authentication failed for user "seir_monitor"
DETAIL:  Role "seir_monitor" does not exist.
```

Every monitor run also prints a `LangChainPendingDeprecationWarning` on stderr. It is cosmetic; ignore it.

![Monitor fails closed: exit 2, role seir_monitor does not exist](images/02-monitor-fails-closed.png)

---

## **Step 4 — Unit tests (inside the app image)**

```bash
docker compose run --rm --no-deps api python -m unittest discover -s tests -p 'test_gate04*.py' -v 2>&1 | tail -4
docker compose run --rm --no-deps api python -m unittest discover -s tests 2>&1 | tail -3
```

**Success check:** `Ran 9 tests` / `OK`, then `Ran 27 tests` / `OK`.

![Unit tests: 9 Gate 04 tests OK, 27 total OK](images/03-unit-tests.png)

---

## **Step 5 — Create the read-only `seir_monitor` login**

```bash
( set -a; . ./.env; set +a; ACK_MONITOR_ROLE=yes bash scripts/gate04_provision_local.sh ) 2>&1 | tail -1 | tee evidence/04-provision-monitor-role.txt
bash scripts/gate04_verify_readonly.sh 2>/dev/null | python3 -m json.tool | tee evidence/05-verify-readonly.txt
```

The parentheses keep both passwords out of your interactive shell's environment.

**Success check:** `Provisioned SELECT-only seir_monitor role; no credentials printed`, then `"role_is_readonly": true` with `"select": true` and `"insert"/"update"/"delete": false` for `accounts`, `transfers` and `ledger_entries`. If it is `false`, **stop** and fix the grants.

![Provisioned seir_monitor, role_is_readonly True, no superuser or CREATEROLE](images/04-provision-and-readonly-check.png)

---

## **Step 6 — Attempt writes as `seir_monitor` (must be denied)**

Each attempt is wrapped in `BEGIN … ROLLBACK`, so nothing can change even if a grant were wrong:

```bash
docker compose exec -T db psql -U seir_monitor -d seir_lab03 -e 2>&1 <<'SQL' | tee evidence/07-write-attempts-denied.txt
SELECT current_user, current_setting('default_transaction_read_only') AS default_read_only;
BEGIN; UPDATE accounts SET balance_cents = balance_cents + 1 WHERE account_id = 1002; ROLLBACK;
BEGIN READ WRITE; INSERT INTO transfers (transfer_id, from_account, to_account, amount_cents) VALUES ('00000000-0000-4000-8000-000000000001', 1001, 1002, 1); ROLLBACK;
BEGIN READ WRITE; UPDATE accounts SET balance_cents = balance_cents + 1 WHERE account_id = 1002; ROLLBACK;
BEGIN READ WRITE; DELETE FROM ledger_entries; ROLLBACK;
SELECT account_id, balance_cents FROM accounts ORDER BY account_id;
SQL
```

**Success check (two layers of defence):**

| **Attempt**                                                 | Error                                                                   |
| ----------------------------------------------------------- | ----------------------------------------------------------------------- |
| **`UPDATE` with the role's default**                        | `cannot execute UPDATE in a read-only transaction`                      |
| **`INSERT` / `UPDATE` / `DELETE` after `BEGIN READ WRITE`** | `permission denied for table transfers` / `accounts` / `ledger_entries` |
| **`SELECT`**                                                | works — balances unchanged                                              |

**Do not** corrupt the ledger to test the critical alerts; Step 9 covers them safely.

![Write attempts as seir_monitor denied, reads still work](images/05-write-attempts-denied.png)

---

## **Step 7 — Baseline scan**

```bash
bash scripts/gate04_scan_local.sh 2>/dev/null | python3 -m json.tool | tee evidence/06-baseline-scan.txt
```

**Success check:** `"verdict": "NO_FINDINGS"`, `"findings": []`, `"actions_executed": []`, `"scanned_transfers": 1` (the `verify.sh` transfer). If the output is empty, re-run without `2>/dev/null` to see the error.

![Baseline scan NO_FINDINGS](images/06-baseline-scan-no-findings.png)

---

## **Step 8 — Trigger the two anomaly rules with real synthetic transfers**

Check balances first (1001 must hold at least $502), then send transfers with **fresh** UUIDs:

```bash
B=http://127.0.0.1:8080; J='Content-Type: application/json'
post() { curl -fsS -X POST $B/v1/transfers -H "$J" -d "{\"transfer_id\":\"$(python3 -c 'import uuid; print(uuid.uuid4())')\",\"from_account\":$1,\"to_account\":$2,\"amount\":\"$3\"}"; echo; }
curl -fsS $B/v1/accounts/1001; echo

# HIGH_VALUE_TRANSFER: $500 or more
post 1001 1002 500.00
bash scripts/gate04_scan_local.sh 2>/dev/null | python3 -m json.tool | tee evidence/08a-high-value-scan.txt

# HIGH_VELOCITY_SOURCE: 4+ transfers from one account in the window (verify.sh + $500 + these two)
post 1001 1002 1.00; post 1001 1002 1.00
bash scripts/gate04_scan_local.sh 2>/dev/null | python3 -m json.tool | tee evidence/08b-high-velocity-scan.txt
```

**Success check (verified run):**

| **Scan**         | Findings                                                   | Verdict              | Recommendation   |
| ---------------- | ---------------------------------------------------------- | -------------------- | ---------------- |
| **after $500**   | `HIGH_VALUE_TRANSFER`, `amount_cents` 50000                | `REVIEW_RECOMMENDED` | `ANALYST_REVIEW` |
| **after 2 × $1** | + `HIGH_VELOCITY_SOURCE`, account 1001, `transfer_count` 4 | `REVIEW_RECOMMENDED` | `ANALYST_REVIEW` |

`actions_executed` stays `[]`. Try other windows: `WINDOW_HOURS=48 bash scripts/gate04_scan_local.sh` works; `WINDOW_HOURS=0` is rejected (`--window-hours must be 1..168`).

![$500 transfer flagged HIGH_VALUE_TRANSFER](images/07-high-value-finding.png)

![Four transfers from 1001 flagged HIGH_VELOCITY_SOURCE](images/08-high-velocity-finding.png)

---

## **Step 9 — Critical rules with mocked evidence (ledger untouched)**

Feed a mocked imbalance and a mocked missing-entry row to the same `analyze()` and `supervisor()` the graph uses. Nothing connects to the database:

```bash
docker compose run --rm --no-deps api python -c "
import json
from monitor.core import report
ev = {'window_hours': 24, 'scanned_transfers': 2, 'large_transfers': [], 'high_velocity': [],
      'unbalanced': [{'transfer_id': '00000000-0000-4000-8000-00000000000a', 'net_delta_cents': 100, 'entries': 2}],
      'missing_entries': [{'transfer_id': '00000000-0000-4000-8000-00000000000b', 'entries': 1}]}
print(json.dumps(report(ev, 'mock-run', 'mock-time'), indent=2, sort_keys=True))" 2>/dev/null | tee evidence/09-critical-rules-mocked.txt
```

**Success check:** `UNBALANCED_LEDGER` and `MISSING_LEDGER_ENTRIES` with `"severity": "critical"`, `"verdict": "ESCALATE_TO_HUMAN"`, recommendation `PAGE_LEDGER_OWNER` ("do not auto-correct balances"), `"actions_executed": []`.

![Mocked critical findings escalate to a human](images/09-critical-rules-escalate-to-human.png)

---

## **Step 10 — Prove the graph shape and that there is no monitoring HTTP route**

```bash
docker compose run --rm --no-deps api python -c "
from monitor.graph import build_graph
g = build_graph().get_graph()
print(list(g.nodes)); print(g.draw_mermaid())" 2>/dev/null | tee evidence/10-graph-no-http-window.txt
curl -fsS http://127.0.0.1:8080/openapi.json | python3 -c 'import sys,json; print(list(json.load(sys.stdin)["paths"]))' | tee -a evidence/10-graph-no-http-window.txt
for p in /monitor /v1/monitor /scan; do echo "$p -> $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8080$p)"; done | tee -a evidence/10-graph-no-http-window.txt
```

(`draw_ascii()` needs the extra `grandalf` package; `draw_mermaid()` does not.)

**Success check:** nodes `__start__, EvidenceCollector, AnomalyAnalyst, GuardianSupervisor, __end__` connected in a straight line; the API paths contain only `/health`, `/ready`, `/db/ready`, `/v1/...` — no monitor route; the probes return `404`. The `monitor` Compose service has no `ports`, runs `read_only: true` with `no-new-privileges`, and only starts with `--profile monitor`.

![Graph nodes in sequence, API routes without a monitor route, 404s, window 0 rejected](images/10-graph-and-no-http-route.png)

---

## **Step 11 — Final audit and local cleanup**

```bash
bash scripts/gate03_audit_local.sh 2>&1 | tee evidence/13-final-audit-and-cleanup.txt
docker compose --profile monitor down 2>&1 | tee -a evidence/13-final-audit-and-cleanup.txt
```

**Success check:** unbalanced query `(0 rows)`, `missing_ledger_transfers` 0, `total_balance_cents` 150000 (verified run: 496.75 / 1003.25, 4 transfers, 8 entries). `down` keeps the volume; erase it with `docker compose down -v` only when authorized.

![Final audit 0 unbalanced, total 150000, containers stopped, volume kept](images/11-final-audit-and-cleanup.png)

---

## **Step 12 — Reports and redaction**

1. Copy `FINAL_INCIDENT_REPORT_TEMPLATE.md` to `evidence/MONITORING_REPORT.md` and fill it from your evidence: run IDs, rules, evidence, severities, recommendations, and the safety answers. See the [completed example](../evidence/MONITORING_REPORT.md).
2. Copy `FINAL_ALL_GATES_CHECKLIST.md` to `evidence/` and tick each item with a link to its evidence from Gates 01–04 — [example](../evidence/FINAL_ALL_GATES_CHECKLIST.md).
3. Gate 04 touches no AWS, but confirm no password leaked into the evidence:

```bash
for k in POSTGRES_PASSWORD MONITOR_PASSWORD; do
  sed -n "s/^$k=//p" .env | tr -d '\r\n' > pw.tmp
  grep -rlF -f pw.tmp evidence docs || echo "CLEAN: $k not in evidence"
done; rm -f pw.tmp
```

---

## **Optional — terminal screenshots with `scripts/capture_run.sh`**

Gate 04 runs entirely in the terminal, so the text files in `evidence/` are the primary evidence. If your instructor also wants screenshots, run the guided script in Git Bash (window about **110 × 40**):

```bash
bash scripts/capture_run.sh
```

It asks you to type `yes` and then deletes the lab volume (synthetic data only), so every number matches this runbook. Then it runs Steps 2–11 in order and pauses 11 times. At each pause, the window title says **SAVE AS docs/images/&lt;name&gt;**. Take the shot with **Win+Shift+S**, save it under that name, and press **Enter**.

The screen is cleared before each pause, so your prompt (user name and folder) never appears. Passwords are never printed, and scan JSON is shown one field per line so each screen fits. Everything, including the raw JSON, is written to `evidence/capture-transcript.txt`. The volume is **kept** at the end.

| **#**  | File in `docs/images/`                    | Shows                                                                     |
| ------ | ----------------------------------------- | ------------------------------------------------------------------------- |
| **1**  | `01-compose-ps-and-verify.png`            | `db` healthy, `api` up, `verify.sh` PASS                                  |
| **2**  | `02-monitor-fails-closed.png`             | `monitor_failure`, exit 2, `Role "seir_monitor" does not exist`           |
| **3**  | `03-unit-tests.png`                       | 9/9 Gate 04 tests, 27/27 all tests                                        |
| **4**  | `04-provision-and-readonly-check.png`     | provisioned, `role_is_readonly: True`, no superuser/CREATEROLE            |
| **5**  | `05-write-attempts-denied.png`            | read-only transaction error, then `permission denied` ×3, reads work      |
| **6**  | `06-baseline-scan-no-findings.png`        | `NO_FINDINGS`, `actions_executed: []`                                     |
| **7**  | `07-high-value-finding.png`               | $500 transfer → `HIGH_VALUE_TRANSFER`                                     |
| **8**  | `08-high-velocity-finding.png`            | 4 transfers from 1001 → `HIGH_VELOCITY_SOURCE`                            |
| **9**  | `09-critical-rules-escalate-to-human.png` | mocked evidence → `ESCALATE_TO_HUMAN`, `PAGE_LEDGER_OWNER`                |
| **10** | `10-graph-and-no-http-route.png`          | 3 nodes in sequence, API routes, 404s, no monitor port, window 0 rejected |
| **11** | `11-final-audit-and-cleanup.png`          | `(0 rows)` unbalanced, 0 missing, 150000, containers stopped, volume kept |

A re-run creates new transfer and run IDs. If you replace the evidence with the screenshot run, update the run IDs in the monitoring report from `evidence/capture-transcript.txt`. After the script ends, the window title shows your folder path again, so crop it out of any later capture. `AUTO=1` skips the pauses (used to test the script).

---

## **Deliverables**

| **Item**                                                         | Evidence                                                                 |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------ |
| **Gates 01–03 still pass**                                       | `evidence/01-preflight.txt`                                              |
| **Monitor fails closed without its own login**                   | `evidence/02-fail-closed-before-provisioning.txt`                        |
| **Unit tests 9/9 and 27/27**                                     | `evidence/03-unit-tests.txt`                                             |
| **SELECT-only `seir_monitor` (inspection + real denied writes)** | `evidence/04`, `05`, `07`                                                |
| **LangGraph Collector → Analyst → Supervisor; no HTTP route**    | `evidence/10-graph-no-http-window.txt`                                   |
| **High-value and high-velocity findings**                        | `evidence/08a`, `08b`                                                    |
| **Critical findings escalate to a human**                        | `evidence/09-critical-rules-mocked.txt`                                  |
| **`actions_executed` always `[]`; integrity 0/0/150000**         | every scan; `evidence/13-final-audit-and-cleanup.txt`                    |
| **Terminal screenshots (optional)**                              | `docs/images/01`–`11-*.png` via `scripts/capture_run.sh`                 |
| **Monitoring report and final checklist**                        | `evidence/MONITORING_REPORT.md`, `evidence/FINAL_ALL_GATES_CHECKLIST.md` |

---

## **Troubleshooting**

| **Symptom**                                                                           | Cause and fix                                                                                                                                                           |
| ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Scan prints `monitor_failure` / `OperationalError`**                                | `seir_monitor` doesn't exist yet or its password differs from `.env` — run Step 5 again (it updates the password). Check `docker compose logs db \| grep seir_monitor`. |
| **`/db/ready` 503 right after `up`, `password authentication failed` for `seir_app`** | The shared volume was created by another gate's password. See Prerequisites.                                                                                            |
| **`MONITOR_PASSWORD must be at least 16 characters`**                                 | Regenerate `.env` with Step 1, then re-run Step 5.                                                                                                                      |
| **`Export MONITOR_PASSWORD from .env`**                                               | You ran the provisioning script without loading `.env`; use the Step 5 command as written.                                                                              |
| **`role_is_readonly: false`**                                                         | Grants are wrong. Stop the lab and fix PostgreSQL grants before continuing.                                                                                             |
| **First scan already shows `HIGH_VELOCITY_SOURCE`**                                   | Old transfers from another gate are in the volume. Use a fresh volume (with approval) or a smaller `WINDOW_HOURS`.                                                      |
| **`ImportError: Install grandalf`**                                                   | You called `draw_ascii()`; use `draw_mermaid()`.                                                                                                                        |
| **Transfer returns `409` in Step 8**                                                  | Insufficient funds or a reused UUID with a different amount — check balances and use fresh UUIDs.                                                                       |
| **Scan output empty with `2>/dev/null`**                                              | The error went to stderr — re-run without `2>/dev/null`.                                                                                                                |
