#!/usr/bin/env bash
# Gate A3 live proof (student addition, T.I.Q.S.). Local Docker only, no AWS.
#
#   bash scripts/a3_live_proof.sh            # from project04_gate_a3/
#
# 1. Disposable Lab 03 stack (Compose project seir-p04-a3, own volume) + 6 synthetic transfers.
# 2. SELECT-only reader role from bank_read/sql/grant_readonly.sql, proven with real write attempts.
# 3. Phase "normal": correlation, input denial, safe 404/403 errors, bad config, header trust.
# 4. Phase "outage": PostgreSQL stopped -> DEPENDENCY_UNAVAILABLE.
# 5. Phase "scan": every audit line validated against the schema and scanned for sensitive data.
# 6. Ledger checksum unchanged; audit logs copied to evidence/; disposable stack removed.
set -euo pipefail
cd "$(dirname "$0")/.."
GATE_DIR="$PWD"
LAB03_DIR="${LAB03_DIR:-$GATE_DIR/../../seir_lab03_gate01}"
[[ -f "$LAB03_DIR/manifest/compose.yaml" && -f "$LAB03_DIR/env/.env" ]] || { echo "STOP: set LAB03_DIR to seir_lab03_gate01" >&2; exit 2; }
export COMPOSE_FILE="$LAB03_DIR/manifest/compose.yaml" COMPOSE_ENV_FILES="$LAB03_DIR/env/.env" COMPOSE_PROJECT_NAME=seir-p04-a3
API=http://127.0.0.1:8080
RUNNER=seir-p04-a3-runner
# Git Bash /tmp is not a path Docker Desktop can bind-mount, so keep audit files in the gate folder.
AUDIT_HOST="$GATE_DIR/.audit-run"
rm -rf "$AUDIT_HOST"
mkdir -p "$AUDIT_HOST"
sql() { docker compose exec -T db psql -U seir_app -d seir_lab03 -v ON_ERROR_STOP=1 -X -q "$@"; }
cleanup() { docker rm -f "$RUNNER" >/dev/null 2>&1 || true; docker compose down -v --rmi local >/dev/null 2>&1 || true; rm -rf "$AUDIT_HOST"; }
trap cleanup EXIT

echo "### Gate A3 live proof ($(date -u +%FT%TZ))"
echo "Disposable Lab 03 stack: Compose project $COMPOSE_PROJECT_NAME (not the retained seir-m3-lab03 volume)"
docker compose up --build -d --wait >/dev/null 2>&1
for _ in $(seq 1 40); do curl -fs "$API/health" >/dev/null && break; sleep 1; done
echo "PostgreSQL: $(sql -tAc 'SHOW server_version')"
for spec in 1001:1002:12.50 1002:1001:3.00 1001:1002:7.25 1001:1002:1.00 1002:1001:20.00 1001:1002:4.75; do
  IFS=: read -r from to amt <<<"$spec"
  uid=$(python3 -c 'import uuid;print(uuid.uuid4())')
  curl -fs -o /dev/null -H 'Content-Type: application/json' \
    -d "{\"transfer_id\":\"$uid\",\"from_account\":$from,\"to_account\":$to,\"amount\":\"$amt\"}" "$API/v1/transfers"
  sleep 0.2
done
echo "Seeded 6 synthetic transfers through the Lab 03 API"
checksum() {
  sql -tAc "SELECT 'accounts='||count(*)||' total_cents='||sum(balance_cents)||' md5='||md5(string_agg(account_id||':'||balance_cents, ',' ORDER BY account_id)) FROM accounts;
            SELECT 'transfers='||count(*)||' md5='||md5(string_agg(transfer_id::text||':'||amount_cents, ',' ORDER BY transfer_id)) FROM transfers;
            SELECT 'ledger_entries='||count(*)||' net_cents='||sum(delta_cents) FROM ledger_entries;"
}
BEFORE="$(checksum)"; echo; echo "--- Ledger checksum BEFORE"; echo "$BEFORE"

echo; echo "--- DoD 7: SELECT-only reader role (grant_readonly.sql) and no write tool"
sql < bank_read/sql/grant_readonly.sql
PW="$(python3 -c 'import secrets;print(secrets.token_hex(24))')"
sql -v pw="$PW" <<<"ALTER ROLE seir_bank_reader PASSWORD :'pw';"
reader() { { docker compose exec -T -e PGPASSWORD="$PW" db psql -h 127.0.0.1 -U seir_bank_reader -d seir_lab03 -X -q -tAc "$1" 2>&1 || true; } | sed -n 1p; }   # denials expected
for stmt in "UPDATE accounts SET balance_cents = 0 WHERE account_id = 1001" "INSERT INTO transfers VALUES (gen_random_uuid(), 1001, 1002, 1, now())" "DELETE FROM transfers"; do
  out="$(reader "$stmt")"; [[ "$out" == *"permission denied"* ]] && r=PASS || r=FAIL; echo "$r  $stmt  ->  ${out#ERROR:  }"
done
grep -hoE '@mcp\.tool\(\)' gateway/server.py | wc -l | xargs -I{} echo "MCP tools defined in gateway/server.py: {} (get_account_summary, get_transaction_history; no write tool)"

NET="$(docker inspect "$(docker compose ps -q db)" --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}' | awk '{print $1}')"
MSYS_NO_PATHCONV=1 docker run -d --name "$RUNNER" --network "$NET" -v "$GATE_DIR:/src:ro" -v "$AUDIT_HOST:/audit" -w /src \
  -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/src -e AUDIT_DIR=/audit \
  -e BANK_READ_DSN="postgresql://seir_bank_reader:$PW@db:5432/seir_lab03" \
  -e BANK_READ_TOKEN="$(python3 -c 'import secrets;print(secrets.token_urlsafe(36))')" \
  -e CURSOR_SIGNING_KEY="$(python3 -c 'import secrets;print(secrets.token_urlsafe(36))')" \
  -e BANK_READ_BASE_URL=http://127.0.0.1:8765 \
  python:3.12-slim-bookworm sleep infinity >/dev/null
docker exec "$RUNNER" pip install -q --no-cache-dir --root-user-action=ignore --disable-pip-version-check -r requirements.txt
echo "MCP SDK $(docker exec "$RUNNER" python -c 'import importlib.metadata as m;print(m.version("mcp"))')"

echo; echo "=== Phase 1: normal (database up)"
docker exec "$RUNNER" python scripts/a3_live_demo.py normal
echo; echo "=== Phase 2: database outage"
docker compose stop db >/dev/null 2>&1; echo "PostgreSQL container stopped"
docker exec "$RUNNER" python scripts/a3_live_demo.py outage
docker compose start db >/dev/null 2>&1; for _ in $(seq 1 30); do sql -tAc 'SELECT 1' >/dev/null 2>&1 && break; sleep 1; done; echo "PostgreSQL restarted"
echo; echo "=== Phase 3: audit log schema and privacy scan"
docker exec "$RUNNER" python scripts/a3_live_demo.py scan

AFTER="$(checksum)"; echo; echo "--- Ledger checksum AFTER"; echo "$AFTER"
[[ "$BEFORE" == "$AFTER" ]] && echo "PASS  ledger unchanged" || { echo "FAIL  ledger changed"; exit 1; }
mkdir -p evidence
cp "$AUDIT_HOST/bank.jsonl" evidence/a3-audit-bank_read.jsonl
cp "$AUDIT_HOST/gateway.jsonl" evidence/a3-audit-mcp_gateway.jsonl
echo "Audit logs saved: evidence/a3-audit-bank_read.jsonl ($(wc -l < evidence/a3-audit-bank_read.jsonl) events), evidence/a3-audit-mcp_gateway.jsonl ($(wc -l < evidence/a3-audit-mcp_gateway.jsonl) events)"
echo "Disposable stack and runner removed on exit."
