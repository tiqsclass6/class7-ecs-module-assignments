#!/usr/bin/env bash
# Gate A2 live proof (student addition, T.I.Q.S.). Local Docker only, no AWS.
#
#   bash scripts/a2_live_proof.sh            # from project04_gate_a2/
#
# 1. Starts a DISPOSABLE Lab 03 stack (Compose project seir-p04-a2, its own volume),
#    seeds 1001/1002 and posts 6 synthetic transfers through the real Lab 03 API.
# 2. Applies bank_read/sql/grant_readonly.sql and proves the role is SELECT-only.
# 3. Runs scripts/a2_live_demo.py: bank adapter auth checks + a real MCP stdio client.
# 4. Compares a ledger checksum before and after: the MCP path must change nothing.
# 5. Removes the disposable stack (docker compose down -v on seir-p04-a2 only).
# Secrets are generated per run and never printed.
set -euo pipefail
cd "$(dirname "$0")/.."
GATE_DIR="$PWD"
LAB03_DIR="${LAB03_DIR:-$GATE_DIR/../../seir_lab03_gate01}"
[[ -f "$LAB03_DIR/manifest/compose.yaml" && -f "$LAB03_DIR/env/.env" ]] || { echo "STOP: set LAB03_DIR to seir_lab03_gate01 (needs manifest/compose.yaml and env/.env)" >&2; exit 2; }
export COMPOSE_FILE="$LAB03_DIR/manifest/compose.yaml" COMPOSE_ENV_FILES="$LAB03_DIR/env/.env" COMPOSE_PROJECT_NAME=seir-p04-a2
[[ "$COMPOSE_PROJECT_NAME" != seir-m3-lab03 ]] || { echo "refusing to touch the retained Lab 03 project" >&2; exit 2; }
API=http://127.0.0.1:8080
sql() { docker compose exec -T db psql -U seir_app -d seir_lab03 -v ON_ERROR_STOP=1 -X -q "$@"; }
cleanup() { docker compose down -v --rmi local >/dev/null 2>&1 || true; }
trap cleanup EXIT

echo "### Gate A2 live proof ($(date -u +%FT%TZ))"
echo "Disposable Lab 03 stack: Compose project $COMPOSE_PROJECT_NAME (not the retained seir-m3-lab03 volume)"
docker compose up --build -d --wait >/dev/null 2>&1
for _ in $(seq 1 40); do curl -fs "$API/health" >/dev/null && break; sleep 1; done
echo "PostgreSQL: $(sql -tAc 'SHOW server_version')"

echo; echo "--- Seed: 6 synthetic transfers through the real Lab 03 API (POST /v1/transfers)"
for spec in 1001:1002:12.50 1002:1001:3.00 1001:1002:7.25 1001:1002:1.00 1002:1001:20.00 1001:1002:4.75; do
  IFS=: read -r from to amt <<<"$spec"
  uid=$(python3 -c 'import uuid;print(uuid.uuid4())')
  code=$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' \
    -d "{\"transfer_id\":\"$uid\",\"from_account\":$from,\"to_account\":$to,\"amount\":\"$amt\"}" "$API/v1/transfers")
  echo "  $from -> $to  \$$amt  HTTP $code"
  sleep 0.2
done

checksum() {
  sql -tAc "SELECT 'accounts='||count(*)||' total_cents='||sum(balance_cents)||' md5='||md5(string_agg(account_id||':'||balance_cents, ',' ORDER BY account_id)) FROM accounts;
            SELECT 'transfers='||count(*)||' md5='||md5(string_agg(transfer_id::text||':'||amount_cents, ',' ORDER BY transfer_id)) FROM transfers;
            SELECT 'ledger_entries='||count(*)||' net_cents='||sum(delta_cents) FROM ledger_entries;"
}
echo; echo "--- Ledger checksum BEFORE the MCP/adapter run"; BEFORE="$(checksum)"; echo "$BEFORE"

echo; echo "--- Apply bank_read/sql/grant_readonly.sql (as the DBA) and set a random password (not shown)"
sql < bank_read/sql/grant_readonly.sql
PW="$(python3 -c 'import secrets;print(secrets.token_hex(24))')"
sql -v pw="$PW" <<<"ALTER ROLE seir_bank_reader PASSWORD :'pw';"
echo "role seir_bank_reader created: $(sql -tAc "SELECT rolname||' login='||rolcanlogin||' super='||rolsuper||' createrole='||rolcreaterole||' createdb='||rolcreatedb FROM pg_roles WHERE rolname='seir_bank_reader'")"
echo; echo "--- Table privileges of seir_bank_reader (has_table_privilege)"
sql -c "SELECT t AS table_name,
          has_table_privilege('seir_bank_reader', t, 'SELECT') AS select_,
          has_table_privilege('seir_bank_reader', t, 'INSERT') AS insert_,
          has_table_privilege('seir_bank_reader', t, 'UPDATE') AS update_,
          has_table_privilege('seir_bank_reader', t, 'DELETE') AS delete_
        FROM unnest(ARRAY['accounts','transfers','ledger_entries']) AS t;"

echo "--- Real write attempts as seir_bank_reader (each must be denied)"
reader() { { docker compose exec -T -e PGPASSWORD="$PW" db psql -h 127.0.0.1 -U seir_bank_reader -d seir_lab03 -X -q -tAc "$1" 2>&1 || true; } | sed -n 1p; }   # denials are expected
for stmt in "UPDATE accounts SET balance_cents = 0 WHERE account_id = 1001" \
            "INSERT INTO transfers VALUES (gen_random_uuid(), 1001, 1002, 1, now())" \
            "DELETE FROM transfers" \
            "SELECT count(*) FROM ledger_entries" \
            "CREATE TABLE stolen (x int)"; do
  out="$(reader "$stmt")"
  [[ "$out" == *"permission denied"* ]] && r=PASS || r=FAIL
  echo "$r  $stmt  ->  ${out#ERROR:  }"
done
echo "SELECT allowed: accounts rows=$(reader 'SELECT count(*) FROM accounts'), transfers rows=$(reader 'SELECT count(*) FROM transfers')"

echo; echo "=== MCP gateway + bank read adapter (python:3.12 container on the stack network)"
NET="$(docker inspect "$(docker compose ps -q db)" --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}' | awk '{print $1}')"; echo "network: $NET"
MSYS_NO_PATHCONV=1 docker run --rm --network "$NET" -v "$GATE_DIR:/src:ro" -w /src \
  -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/src \
  -e BANK_READ_DSN="postgresql://seir_bank_reader:$PW@db:5432/seir_lab03" \
  -e BANK_READ_TOKEN="$(python3 -c 'import secrets;print(secrets.token_urlsafe(36))')" \
  -e CURSOR_SIGNING_KEY="$(python3 -c 'import secrets;print(secrets.token_urlsafe(36))')" \
  -e BANK_READ_BASE_URL=http://127.0.0.1:8765 \
  python:3.12-slim-bookworm sh -c "pip install -q --no-cache-dir --root-user-action=ignore --disable-pip-version-check -r requirements.txt && python -c 'import mcp,importlib.metadata as m;print(\"mcp SDK\", m.version(\"mcp\"))' && python scripts/a2_live_demo.py"

echo; echo "--- Ledger checksum AFTER"; AFTER="$(checksum)"; echo "$AFTER"
[[ "$BEFORE" == "$AFTER" ]] && echo "PASS  ledger unchanged by the MCP/adapter run" || { echo "FAIL  ledger changed"; exit 1; }
echo; echo "Disposable stack removed on exit (docker compose down -v, project $COMPOSE_PROJECT_NAME)."
