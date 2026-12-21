#!/usr/bin/env bash
# Gate B2 loopback proof. Local Docker only. No AWS and no public listener.
set -euo pipefail
cd "$(dirname "$0")/.."
GATE_DIR="$PWD"
A4_DIR="$GATE_DIR/../project04_gate_a4"
LAB03_DIR="${LAB03_DIR:-$GATE_DIR/../../seir_lab03_gate01}"
[[ -f "$LAB03_DIR/manifest/compose.yaml" && -f "$LAB03_DIR/env/.env" ]] || { echo "STOP: set LAB03_DIR to seir_lab03_gate01" >&2; exit 2; }
export COMPOSE_FILE="$LAB03_DIR/manifest/compose.yaml" COMPOSE_ENV_FILES="$LAB03_DIR/env/.env" COMPOSE_PROJECT_NAME=seir-p04-b2
RUNNER=seir-p04-b2-runner
sql() { docker compose exec -T db psql -U seir_app -d seir_lab03 -v ON_ERROR_STOP=1 -X -q "$@"; }
dexec() { MSYS_NO_PATHCONV=1 docker exec "$@"; }
cleanup() {
  docker rm -f "$RUNNER" >/dev/null 2>&1 || true
  docker compose down -v --rmi local >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "### Gate B2 loopback proof ($(date -u +%FT%TZ))"
echo "Disposable Lab 03 stack: Compose project $COMPOSE_PROJECT_NAME"
echo "Issuer: disposable HTTPS JWKS on 127.0.0.1 inside the proof container"
echo "Audience: https://mcp-auth.seir-b3.internal/mcp"
docker compose up --build -d --wait >/dev/null
for _ in $(seq 1 40); do curl -fs http://127.0.0.1:8080/health >/dev/null && break; sleep 1; done
echo "PostgreSQL: $(sql -tAc 'SHOW server_version')"
sql < "$A4_DIR/bank_read/sql/grant_readonly.sql"
PW="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
sql -v pw="$PW" <<<"ALTER ROLE seir_bank_reader PASSWORD :'pw';"
TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(36))')"
CURSOR="$(python3 -c 'import secrets; print(secrets.token_urlsafe(36))')"

NET="$(docker inspect "$(docker compose ps -q db)" --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}' | awk '{print $1}')"
MSYS_NO_PATHCONV=1 docker run -d --name "$RUNNER" --network "$NET" \
  -v "$GATE_DIR:/b2:ro" -v "$A4_DIR:/a4:ro" -w /b2 \
  -e PYTHONDONTWRITEBYTECODE=1 \
  python:3.12-slim-bookworm sleep infinity >/dev/null

dexec "$RUNNER" pip install -q --no-cache-dir --root-user-action=ignore --disable-pip-version-check \
  -r /b2/requirements.txt -r /a4/requirements.txt httpx2
dexec "$RUNNER" python -c 'import urllib.request; urllib.request.urlretrieve("https://openpolicyagent.org/downloads/v1.18.2/opa_linux_amd64_static", "/tmp/opa")'
dexec "$RUNNER" chmod +x /tmp/opa

dexec -d -e BANK_READ_DSN="postgresql://seir_bank_reader:${PW}@db:5432/seir_lab03" \
  -e BANK_READ_TOKEN="$TOKEN" -e CURSOR_SIGNING_KEY="$CURSOR" -e PYTHONPATH=/a4 \
  -e B2_BANK_SPY=/tmp/b2-bank-spy.jsonl \
  "$RUNNER" python /b2/scripts/b2_bank_spy.py
dexec -d -e BANK_READ_BASE_URL=http://127.0.0.1:8765 -e BANK_READ_TOKEN="$TOKEN" \
  -e CURSOR_SIGNING_KEY="$CURSOR" -e PYTHONPATH=/a4 -e B2_LOOPBACK_ONLY=yes \
  "$RUNNER" python /b2/scripts/start_private_mcp.py
dexec -d "$RUNNER" /tmp/opa run --server --addr 127.0.0.1:8181 /b2/policies/banking.rego
dexec -d "$RUNNER" python /b2/scripts/b2_local_issuer.py

for _ in $(seq 1 40); do
  dexec "$RUNNER" python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8765/internal/health", timeout=1)' >/dev/null 2>&1 && break
  sleep 1
done
for _ in $(seq 1 40); do
  dexec "$RUNNER" test -f /tmp/b2-issuer/issuer.crt && break
  sleep 1
done

dexec -d \
  -e MCP_ISSUER=https://127.0.0.1:8443 \
  -e MCP_JWKS_URL=https://127.0.0.1:8443/jwks \
  -e MCP_AUDIENCE=https://mcp-auth.seir-b3.internal/mcp \
  -e SSL_CERT_FILE=/tmp/b2-issuer/issuer.crt \
  -e B2_LOOPBACK_ONLY=yes -e PYTHONPATH=/b2 \
  "$RUNNER" sh -c 'python /b2/scripts/b2_proxy_launch.py >/tmp/b2-proxy.log 2>&1'

for _ in $(seq 1 40); do
  dexec "$RUNNER" python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=1)' >/dev/null 2>&1 && break
  sleep 1
done

dexec \
  -e MCP_ISSUER=https://127.0.0.1:8443 \
  -e MCP_AUDIENCE=https://mcp-auth.seir-b3.internal/mcp \
  -e SSL_CERT_FILE=/tmp/b2-issuer/issuer.crt \
  -e PYTHONPATH=/b2 \
  -e B2_PROXY_LOG=/tmp/b2-proxy.log \
  "$RUNNER" python /b2/scripts/b2_live_demo.py
