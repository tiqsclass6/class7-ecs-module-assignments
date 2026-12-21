#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
unset OPENSSL_CONF
: "${AWS_REGION:?}" "${CONFIRM_ACCOUNT_ID:?}" "${B3_TLS_SECRET_NAME:?}"
actual=$(aws sts get-caller-identity --query Account --output text)
[[ "$actual" == "$CONFIRM_ACCOUNT_ID" ]] || { echo 'AWS account mismatch' >&2; exit 2; }
[[ "${ACK_B3_ROTATE_TLS:-}" == yes ]] || { echo 'Set ACK_B3_ROTATE_TLS=yes' >&2; exit 2; }
aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id "$B3_TLS_SECRET_NAME" >/dev/null
work="$PWD/.tls-build"
rm -rf "$work"
mkdir -p "$work"
trap 'rm -rf "$work"' EXIT
umask 077
# This OpenSSL build cannot open MSYS /c/ paths, so certificate files use the working directory.
cd "$work"
openssl req -x509 -newkey rsa:3072 -nodes -days 7 -sha256 -subj //CN=SEIR-B3-LAB-CA \
  -keyout ca.key -out ca.crt >/dev/null 2>&1
openssl req -newkey rsa:3072 -nodes -subj //CN=bank.seir-b3.internal \
  -keyout leaf.key -out leaf.csr >/dev/null 2>&1
cat > extensions <<EXT
subjectAltName=DNS:bank.seir-b3.internal
extendedKeyUsage=serverAuth
keyUsage=digitalSignature,keyEncipherment
basicConstraints=CA:FALSE
EXT
openssl x509 -req -in leaf.csr -CA ca.crt -CAkey ca.key \
  -CAcreateserial -out leaf.crt -days 7 -sha256 -extfile extensions >/dev/null 2>&1
openssl req -newkey rsa:3072 -nodes -subj //CN=mcp-auth.seir-b3.internal \
  -keyout proxy.key -out proxy.csr >/dev/null 2>&1
cat > proxy_extensions <<EXT
subjectAltName=DNS:mcp-auth.seir-b3.internal
extendedKeyUsage=serverAuth
keyUsage=digitalSignature,keyEncipherment
basicConstraints=CA:FALSE
EXT
openssl x509 -req -in proxy.csr -CA ca.crt -CAkey ca.key \
  -out proxy.crt -days 7 -sha256 -extfile proxy_extensions >/dev/null 2>&1
openssl verify -CAfile ca.crt leaf.crt proxy.crt
cd - >/dev/null
work_py="$work"
if command -v cygpath >/dev/null 2>&1; then
  work_py="$(cygpath -w "$work")"
fi
python3 - "$work_py" <<'PY'
import pathlib, json, sys
p = pathlib.Path(sys.argv[1])
fields = {'ca_cert':'ca.crt','leaf_cert':'leaf.crt','leaf_key':'leaf.key','proxy_cert':'proxy.crt','proxy_key':'proxy.key'}
(p/'payload.json').write_text(json.dumps({k: (p/v).read_text() for k, v in fields.items()}))
PY
payload_uri="file://$work/payload.json"
if command -v cygpath >/dev/null 2>&1; then
  payload_uri="file://$(cygpath -w "$work/payload.json")"
fi
aws secretsmanager put-secret-value --region "$AWS_REGION" --secret-id "$B3_TLS_SECRET_NAME" \
  --secret-string "$payload_uri" --query VersionId --output text >/dev/null
echo 'Classroom TLS secret rotated. Redeploy B3 tasks before clients trust the new CA.'
(
  cd "$work"
  openssl x509 -in ca.crt -noout -enddate
  openssl x509 -in leaf.crt -noout -enddate
  openssl x509 -in proxy.crt -noout -enddate
)

