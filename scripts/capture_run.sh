#!/usr/bin/env bash
# Guided Lab 03 Gate 04 run for taking REAL terminal screenshots.
#
# Run from Git Bash in the gate04 folder:   bash scripts/capture_run.sh
#
# It runs the runbook steps in order, clears the screen before each screenshot
# point, puts the file name to save in the window title, and waits for Enter.
# The screen is cleared first, so the shell prompt (user name and folder path)
# never appears in a screenshot. Passwords are never printed.
# Take each screenshot with Win+Shift+S (window or rectangle), then save it to
# docs/images/<name shown>. All output, including the raw JSON of every scan,
# is also written to evidence/capture-transcript.txt (overwritten).
#
# It starts from an EMPTY database (docker compose down -v deletes the lab's
# synthetic-data volume), so the first scan is a clean NO_FINDINGS baseline,
# and it KEEPS the volume at the end, as the README asks.
#
# Make the Git Bash window about 110 columns x 40 rows so each screen fits.
# AUTO=1 skips the pauses (used to test the script).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2

B=http://127.0.0.1:8080
J='Content-Type: application/json'
LOG="${LOG:-evidence/capture-transcript.txt}"
PROJECT="${COMPOSE_PROJECT_NAME:-seir-m3-lab03}"
# Bare command name, so no Windows path (user name) ever shows on screen.
PY=python3; command -v python3 >/dev/null || PY=python
NOISE='LangChainPendingDeprecationWarning|from langgraph.checkpoint|^ ?(Container|Network|Volume) '

[[ -f .env ]] && ! grep -q CHANGE_THIS .env || { echo 'STOP: create .env first (runbook Step 1).' >&2; exit 2; }
grep -q '^MONITOR_PASSWORD=' .env || { echo 'STOP: .env has no MONITOR_PASSWORD (runbook Step 1).' >&2; exit 2; }
docker info >/dev/null 2>&1 || { echo 'STOP: Docker Desktop is not running.' >&2; exit 2; }
docker compose --profile monitor config --quiet || exit 2
mkdir -p evidence docs/images

title() { printf '\033]0;%s\007' "$1"; }
header() { echo; echo "### $1"; } >> "$LOG"
cmd() { printf '\033[1;36m$ %s\033[0m\n' "$1"; printf '$ %s\n' "$1" >> "$LOG"; }
# Print the command like a prompt, run it, hide LangGraph/Compose noise, copy output to the transcript.
run() { cmd "$1"; bash -c "$1" 2>&1 | grep -vE "$NOISE" | tee -a "$LOG"; }
shot() {
  if [[ -z "${AUTO:-}" ]]; then
    title "Lab 03 Gate 04 - SAVE AS docs/images/$1 - then press Enter"
    read -r _
  fi
  title "Lab 03 Gate 04"
}
# One JSON object -> short readable lines (top-level fields, one line per finding/privilege).
fmt() {
  "$PY" -c '
import sys, json
d = json.loads(sys.stdin.read())
for k in sorted(d):
    v = d[k]
    if isinstance(v, list):
        print(f"{k}: []" if not v else f"{k}:")
        for item in v: print("   - " + json.dumps(item, sort_keys=True))
    else:
        print(f"{k}: {v}")'
}
# Run a monitor command: raw JSON to the transcript, readable form on screen and in the transcript.
monitor() {
  cmd "$1"
  local out; out="$(bash -c "$1" 2>/dev/null | tail -1)"
  echo "raw: $out" >> "$LOG"
  printf '%s' "$out" | fmt | tee -a "$LOG"
}
uuid() { "$PY" -c 'import uuid; print(uuid.uuid4())'; }
post() {
  local body="{\"transfer_id\":\"$(uuid)\",\"from_account\":$1,\"to_account\":$2,\"amount\":\"$3\"}"
  run "curl -fsS -X POST $B/v1/transfers -H '$J' -d '$body'; echo"
}
balances() { run "curl -fsS $B/v1/accounts/1001; echo; curl -fsS $B/v1/accounts/1002; echo"; }
wait_api() { for _ in $(seq 1 40); do curl -fs "$B/health" >/dev/null && return 0; sleep 1; done; echo 'API did not come up' >&2; return 1; }

title "Lab 03 Gate 04"
if [[ -z "${AUTO:-}" ]]; then
  echo "This deletes the lab database volume ${PROJECT}_pgdata (synthetic data only) and starts fresh."
  echo 'Gate 04 needs no AWS. Make this window about 110 x 40 before you start.'
  read -r -p 'Type yes to continue: ' ok; [[ "$ok" == yes ]] || exit 0
fi

: > "$LOG"
echo "Lab 03 Gate 04 transcript — run started $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$LOG"

clear; header "Start from an empty database and build both images"
run 'docker compose --profile monitor down -v'
echo 'Building the app and monitor images (first time takes a few minutes)...'
docker compose --profile monitor build >/dev/null 2>&1 || { echo 'Build failed: run docker compose --profile monitor build' >&2; exit 1; }

clear; header "1. Start the stack and verify Gates 01-03 (Step 2)"
run 'docker compose up -d --wait && echo "db healthy, api started"'
wait_api
run "docker compose ps --format 'table {{.Service}}\t{{.Status}}\t{{.Ports}}'"
run 'bash scripts/verify.sh'
shot 01-compose-ps-and-verify.png

clear; header "2. The monitor fails closed before its login exists (Step 3)"
run 'bash scripts/gate04_scan_local.sh; echo "exit=$?"'
run 'docker compose logs db --no-log-prefix | grep -m2 seir_monitor'
shot 02-monitor-fails-closed.png

clear; header "3. Unit tests inside the app image (Step 4)"
run "docker compose run --rm --no-deps api python -m unittest discover -s tests -p 'test_gate04*.py' -v"
run 'docker compose run --rm --no-deps api python -m unittest discover -s tests 2>&1 | tail -3'
shot 03-unit-tests.png

clear; header "4. Provision seir_monitor and inspect its privileges (Step 5)"
run '( set -a; . ./.env; set +a; ACK_MONITOR_ROLE=yes bash scripts/gate04_provision_local.sh )'
monitor 'bash scripts/gate04_verify_readonly.sh'
run "docker compose exec -T db psql -U seir_app -d seir_lab03 -c \"SELECT rolname, rolsuper, rolcreaterole, rolcreatedb, rolconfig FROM pg_roles WHERE rolname = 'seir_monitor';\""
shot 04-provision-and-readonly-check.png

clear; header "5. Write attempts as seir_monitor are denied (Step 6)"
cmd 'docker compose exec -T db psql -U seir_monitor -d seir_lab03 -q   # each attempt inside BEGIN ... ROLLBACK'
docker compose exec -T db psql -U seir_monitor -d seir_lab03 -q 2>&1 <<'SQL' | tee -a "$LOG"
SELECT current_user, current_setting('default_transaction_read_only') AS default_read_only;
\echo '-- role default (read-only): UPDATE accounts'
BEGIN; UPDATE accounts SET balance_cents = balance_cents + 1 WHERE account_id = 1002; ROLLBACK;
\echo '-- BEGIN READ WRITE: INSERT INTO transfers'
BEGIN READ WRITE; INSERT INTO transfers (transfer_id, from_account, to_account, amount_cents) VALUES ('00000000-0000-4000-8000-000000000001', 1001, 1002, 1); ROLLBACK;
\echo '-- BEGIN READ WRITE: UPDATE accounts'
BEGIN READ WRITE; UPDATE accounts SET balance_cents = balance_cents + 1 WHERE account_id = 1002; ROLLBACK;
\echo '-- BEGIN READ WRITE: DELETE FROM ledger_entries'
BEGIN READ WRITE; DELETE FROM ledger_entries; ROLLBACK;
\echo '-- reads still work'
SELECT account_id, balance_cents FROM accounts ORDER BY account_id;
SQL
shot 05-write-attempts-denied.png

clear; header "6. Baseline scan (Step 7)"
monitor 'bash scripts/gate04_scan_local.sh'
shot 06-baseline-scan-no-findings.png

clear; header "7. HIGH_VALUE_TRANSFER (Step 8)"
post 1001 1002 500.00
balances
monitor 'bash scripts/gate04_scan_local.sh'
shot 07-high-value-finding.png

clear; header "8. HIGH_VELOCITY_SOURCE: 4 transfers from 1001 (verify.sh + 500.00 + 2 x 1.00) (Step 8)"
post 1001 1002 1.00
post 1001 1002 1.00
monitor 'bash scripts/gate04_scan_local.sh'
shot 08-high-velocity-finding.png

clear; header "9. Critical rules with MOCKED evidence, ledger untouched (Step 9)"
monitor 'docker compose run --rm --no-deps -T api python - < scripts/gate04_mock_critical.py'
shot 09-critical-rules-escalate-to-human.png

clear; header "10. Graph shape, no monitoring HTTP route, window limits (Step 10)"
run "docker compose run --rm --no-deps api python -c \"from monitor.graph import build_graph; g = build_graph().get_graph(); print('nodes:', list(g.nodes)); print('edges:', sorted((e.source, e.target) for e in g.edges))\""
run "curl -fsS $B/openapi.json | $PY -c 'import sys, json; print(\"API routes:\", list(json.load(sys.stdin)[\"paths\"]))'"
run "for p in /monitor /v1/monitor /scan; do echo \"\$p -> HTTP \$(curl -s -o /dev/null -w '%{http_code}' $B\$p)\"; done"
run "docker compose --profile monitor config --format json | $PY -c 'import sys, json; m = json.load(sys.stdin)[\"services\"][\"monitor\"]; print(\"monitor service: ports =\", m.get(\"ports\", \"none\"), \"| read_only =\", m.get(\"read_only\"), \"|\", m.get(\"security_opt\"))'"
run 'WINDOW_HOURS=0 bash scripts/gate04_scan_local.sh 2>&1 | tail -1; echo "exit=${PIPESTATUS[0]}"'
shot 10-graph-and-no-http-route.png

clear; header "11. Final integrity audit and local cleanup (Step 11)"
run 'bash scripts/gate03_audit_local.sh | grep -vE "^\([1-9][0-9]* rows?\)$|^$"'   # keeps the (0 rows) of the unbalanced query
run "docker compose --profile monitor down 2>/dev/null; docker ps -a --filter name=$PROJECT --format '{{.Names}}' | grep . || echo '(no lab containers running)'"
run "docker volume ls --filter name=$PROJECT --format '{{.Name}}'   # volume kept"
shot 11-final-audit-and-cleanup.png

title "Lab 03 Gate 04 - done"
echo; echo "Done. Transcript: $LOG   Screenshots go in docs/images/ (11 files)."
