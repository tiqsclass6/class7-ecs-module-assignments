#!/usr/bin/env bash
# Guided Lab 03 Gate 01 run for taking REAL terminal screenshots.
#
# Run from Git Bash in the gate01 folder:   bash scripts/capture_run.sh
#
# It runs the runbook steps in order, clears the screen before each screenshot
# point, puts the file name to save in the window title, and waits for Enter.
# The screen is cleared first, so the shell prompt (user name and folder path)
# never appears in a screenshot.
# Take each screenshot with Win+Shift+S (window or rectangle), then save it to
# docs/images/<name shown>. All output is also written to
# deliverables/transcript.txt (overwritten).
#
# It starts from an EMPTY database (docker compose down -v deletes the lab's
# synthetic-data volume) so balances match the runbook's expected values, and
# deletes the volume again at the end (acceptance item "volume deleted").
#
# AUTO=1 skips the pauses (used to test the script).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2

export COMPOSE_FILE=manifest/compose.yaml
export COMPOSE_ENV_FILES=env/.env
B=http://127.0.0.1:8080
LOG=deliverables/transcript.txt
PY="$(command -v python3 || command -v python)"

[[ -f env/.env ]] && ! grep -q CHANGE_THIS env/.env || { echo 'STOP: create env/.env first (runbook Step 1).' >&2; exit 2; }
docker info >/dev/null 2>&1 || { echo 'STOP: Docker Desktop is not running.' >&2; exit 2; }
docker compose config --quiet || exit 2

title() { printf '\033]0;%s\007' "$1"; }
header() { echo; echo "### $1"; } >> "$LOG"
# Print the command like a prompt, run it, and copy output to the transcript.
run() {
  printf '\033[1;36m$ %s\033[0m\n' "$1"
  printf '$ %s\n' "$1" >> "$LOG"
  bash -c "$1" 2>&1 | tee -a "$LOG"
}
shot() {
  if [[ -z "${AUTO:-}" ]]; then
    title "Lab 03 Gate 01 - $1"
    read -r _
  fi
  title "Lab 03 Gate 01"
}
wait_api() { for _ in $(seq 1 30); do curl -fs "$B/health" >/dev/null && return 0; sleep 1; done; echo 'API did not come up' >&2; return 1; }
wait_db()  { for _ in $(seq 1 40); do [[ "$(docker inspect -f '{{.State.Health.Status}}' seir-m3-lab03-db-1 2>/dev/null)" == healthy ]] && return 0; sleep 2; done; return 1; }

title "Lab 03 Gate 01"
if [[ -z "${AUTO:-}" ]]; then
  echo 'This deletes the lab database volume (synthetic data only) and starts fresh.'
  read -r -p 'Type yes to continue: ' ok; [[ "$ok" == yes ]] || exit 0
fi

: > "$LOG"
echo "Lab 03 Gate 01 transcript — run started $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$LOG"

clear; header "Start from an empty database"
run 'docker compose down -v'

header "2. Unit tests (Step 2)"
run 'MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/src" -w /src -e PYTHONDONTWRITEBYTECODE=1 python:3.12-slim-bookworm sh -c "pip install -q --no-cache-dir --root-user-action=ignore -r requirements-dev.txt && python -m pytest tests/ -v -p no:cacheprovider" 2>&1 | grep -E "PASSED|FAILED|ERROR|passed|failed"'

header "3. Build and start (Step 3)"
run 'docker compose up --build -d 2>&1 | tail -4'
wait_db; wait_api
clear; header "1. docker compose ps"
run 'docker compose ps'
shot 01-docker-compose-ps.png

clear; header "4. API checks (Step 4)"
run "curl -fsS $B/health; echo; curl -fsS $B/ready; echo; curl -fsS $B/db/ready; echo; curl -fsS $B/v1/accounts/1001; echo; curl -fsS $B/v1/accounts/1002; echo"
run "curl -fsS $B/v1/interest -H 'Content-Type: application/json' -d '{\"principal\":\"1000.00\",\"annual_rate_percent\":\"5.00\",\"years\":2}'; echo"
shot 06-api-checks.png

clear; header "5. Sample transfer and replay (Step 5)"
TID="$("$PY" -c 'import uuid; print(uuid.uuid4())')"
BODY="{\"transfer_id\":\"$TID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"25.00\"}"
run "curl -fsS $B/v1/transfers -H 'Content-Type: application/json' -d '$BODY'; echo"
run "curl -fsS $B/v1/transfers -H 'Content-Type: application/json' -d '$BODY'; echo"
run "curl -fsS $B/v1/accounts/1001; echo; curl -fsS $B/v1/accounts/1002; echo"
echo "Sample transfer UUID: $TID" >> "$LOG"
shot 04-sample-transfer-replay.png

clear; header "6. verify.sh (Step 6)"
run 'bash scripts/verify.sh'
shot 02-verify-sh-pass.png

clear; header "7a. SQL accounts (Step 7)"
run "docker compose exec -T db psql -U seir_app -d seir_lab03 -c 'SELECT account_id, balance_cents FROM accounts ORDER BY account_id;'"
shot 03a-sql-accounts.png

clear; header "7b. SQL ledger net per transfer (Step 7)"
run "docker compose exec -T db psql -U seir_app -d seir_lab03 -c 'SELECT transfer_id, count(*) AS rows, sum(delta_cents) AS net FROM ledger_entries GROUP BY transfer_id ORDER BY transfer_id;'"
shot 03b-sql-ledger-net.png

clear; header "8. Persistence across an API restart (Step 8)"
run "curl -fsS $B/v1/accounts/1001; echo"
run 'docker compose restart api 2>&1 | tail -1'
wait_api
run "curl -fsS $B/v1/accounts/1001; echo"
shot 07-api-restart-persistence.png

clear; header "9. Negative exercises (Step 9)"
nid() { "$PY" -c 'import uuid; print(uuid.uuid4())'; }
post() { curl -s -o /dev/null -w "$1: %{http_code}\n" "$B/v1/transfers" -H 'Content-Type: application/json' -d "$2"; }
printf '\033[1;36m$ # Step 9 negative exercises\033[0m\n'
echo '$ # Step 9 negative exercises' >> "$LOG"
{
  post overdraft "{\"transfer_id\":\"$(nid)\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"5000.00\"}"
  for amt in 1.001 0.00 -1.00 1e6; do
    post "amount $amt" "{\"transfer_id\":\"$(nid)\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"$amt\"}"
  done
  post 'unknown account' "{\"transfer_id\":\"$(nid)\",\"from_account\":9999,\"to_account\":1002,\"amount\":\"1.00\"}"
  curl -s -o /dev/null -w "unknown GET: %{http_code}\n" "$B/v1/accounts/9999"
  ID="$(nid)"
  curl -s -o /dev/null "$B/v1/transfers" -H 'Content-Type: application/json' -d "{\"transfer_id\":\"$ID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"2.00\"}"
  post 'reused id, new amount' "{\"transfer_id\":\"$ID\",\"from_account\":1001,\"to_account\":1002,\"amount\":\"3.00\"}"
} 2>&1 | tee -a "$LOG"

header "10. Database outage and recovery (Step 10)"
echo | tee -a "$LOG"
run 'docker compose stop db 2>&1 | tail -1'
sleep 3
run "curl -s -o /dev/null -w 'health: %{http_code}\n' $B/health; curl -s -o /dev/null -w 'ready: %{http_code}\n' $B/ready; curl -s -o /dev/null -w 'db/ready: %{http_code}\n' $B/db/ready; curl -s $B/db/ready; echo"
run 'docker compose start db 2>&1 | tail -1'
wait_db; sleep 2
run "curl -fsS $B/db/ready; echo"
shot 05-status-codes-db-outage.png

clear; header "Final balances and ledger before cleanup"
run "curl -fsS $B/v1/accounts/1001; echo; curl -fsS $B/v1/accounts/1002; echo"
run "docker compose exec -T db psql -U seir_app -d seir_lab03 -c 'SELECT transfer_id, count(*) AS rows, sum(delta_cents) AS net FROM ledger_entries GROUP BY transfer_id ORDER BY transfer_id;' -c 'SELECT sum(balance_cents) AS total_cents FROM accounts;'"

header "Cleanup: delete the volume (lab complete)"
run 'docker compose down -v'
run "docker volume ls --filter name=seir-m3-lab03 --format '{{.Name}}' | grep . || echo '(no lab volume left)'"
title "Lab 03 Gate 01 — done"
echo; echo "Done. Transcript: $LOG   Sample transfer UUID: $TID"
