#!/usr/bin/env bash
# Classroom issuer for Gate B3. Public HTTPS JWKS and a client-authenticated token endpoint.
# The MCP gateway verifies these tokens and does not hold the signing key.
set -euo pipefail
cd "$(dirname "$0")/.."
unset OPENSSL_CONF
: "${AWS_REGION:?}" "${CONFIRM_ACCOUNT_ID:?}"
[[ "${ACK_B3_CLASSROOM_ISSUER:-}" == yes ]] || { echo 'ACK_B3_CLASSROOM_ISSUER=yes required' >&2; exit 2; }
actual=$(aws sts get-caller-identity --query Account --output text)
[[ "$actual" == "$CONFIRM_ACCOUNT_ID" ]] || { echo 'AWS account mismatch' >&2; exit 2; }

FUNC=seir-m3-project04-b3-issuer
ROLE=seir-m3-project04-b3-issuer
SIGNING_SECRET=seir/m3/project04/b3/issuer-signing
CLIENT_SECRET_NAME=seir/m3/project04/b3/issuer-client
AUDIENCE=${MCP_AUDIENCE:-https://mcp-auth.seir-b3.internal/mcp}
BANK_AUDIENCE=${BANK_AUDIENCE:-https://bank.seir-b3.internal/bank-read}
CLIENT_ID=${ISSUER_CLIENT_ID:-classroom-observer}
BUILD="$PWD/.issuer-build"

if aws lambda get-function --region "$AWS_REGION" --function-name "$FUNC" >/dev/null 2>&1; then
  echo 'Issuer function already exists; inspect it before modifying' >&2
  exit 2
fi
if aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id "$SIGNING_SECRET" >/dev/null 2>&1; then
  echo 'Issuer signing secret already exists; refusing overwrite' >&2
  exit 2
fi
if aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id "$CLIENT_SECRET_NAME" >/dev/null 2>&1; then
  echo 'Issuer client secret already exists; refusing overwrite' >&2
  exit 2
fi

winpath() {
  if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s\n' "$1"; fi
}

rm -rf "$BUILD"
mkdir -p "$BUILD/package"
trap 'rm -f "$BUILD/signing.pem" "$BUILD/client.secret" "$BUILD/issuer.zip"' EXIT

MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /bin/bash \
  -v "$(winpath "$BUILD/package"):/out" \
  public.ecr.aws/lambda/python:3.12 \
  -lc 'pip install --no-cache-dir -t /out "PyJWT>=2.9,<3" "cryptography>=42,<46" && chmod -R a+rX /out'
cp issuer/handler.py "$BUILD/package/handler.py"

openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out "$BUILD/signing.pem" >/dev/null 2>&1
openssl rand -hex 32 | tr -d '\r\n' > "$BUILD/client.secret"
[[ -s "$BUILD/signing.pem" && -s "$BUILD/client.secret" ]] || { echo 'Issuer key material was not created' >&2; exit 2; }

aws secretsmanager create-secret --region "$AWS_REGION" --name "$SIGNING_SECRET" \
  --secret-string "file://$(winpath "$BUILD/signing.pem")" --query ARN --output text >/dev/null
aws secretsmanager create-secret --region "$AWS_REGION" --name "$CLIENT_SECRET_NAME" \
  --secret-string "file://$(winpath "$BUILD/client.secret")" --query ARN --output text >/dev/null
SIGNING_ARN=$(aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id "$SIGNING_SECRET" --query ARN --output text)
CLIENT_ARN=$(aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id "$CLIENT_SECRET_NAME" --query ARN --output text)

python3 - "$actual" "$BUILD/trust.json" <<'PY'
import json, sys
account, path = sys.argv[1], sys.argv[2]
doc = {
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": "lambda.amazonaws.com"},
    "Action": "sts:AssumeRole",
    "Condition": {"StringEquals": {"aws:SourceAccount": account}}
  }]
}
open(path, "w", encoding="utf-8").write(json.dumps(doc))
PY
aws iam create-role --role-name "$ROLE" --assume-role-policy-document "file://$(winpath "$BUILD/trust.json")" >/dev/null
aws iam attach-role-policy --role-name "$ROLE" --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole

python3 - "$SIGNING_ARN" "$CLIENT_ARN" "$BUILD/secrets-policy.json" <<'PY'
import json, sys
signing, client, path = sys.argv[1], sys.argv[2], sys.argv[3]
doc = {
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": "secretsmanager:GetSecretValue",
    "Resource": [signing, client]
  }]
}
open(path, "w", encoding="utf-8").write(json.dumps(doc))
PY
aws iam put-role-policy --role-name "$ROLE" --policy-name ReadIssuerSecrets --policy-document "file://$(winpath "$BUILD/secrets-policy.json")"
ROLE_ARN=$(aws iam get-role --role-name "$ROLE" --query Role.Arn --output text)

python3 - "$BUILD/package" "$BUILD/issuer.zip" <<'PY'
import pathlib, sys, zipfile
root = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as archive:
    for path in root.rglob("*"):
        if path.is_file():
            archive.write(path, path.relative_to(root).as_posix())
PY

created=no
for _ in $(seq 1 12); do
  if aws lambda create-function --region "$AWS_REGION" --function-name "$FUNC" \
    --runtime python3.12 --role "$ROLE_ARN" --handler handler.handler \
    --timeout 15 --memory-size 256 --zip-file "fileb://$(winpath "$BUILD/issuer.zip")" \
    --environment "Variables={ISSUER=https://pending.invalid,MCP_AUDIENCE=$AUDIENCE,BANK_AUDIENCE=$BANK_AUDIENCE,CLIENT_ID=$CLIENT_ID,SIGNING_SECRET_ARN=$SIGNING_ARN,CLIENT_SECRET_ARN=$CLIENT_ARN}" \
    >/dev/null 2>"$BUILD/create.err"; then
    created=yes
    break
  fi
  if ! grep -q 'cannot be assumed\|InvalidParameterValueException' "$BUILD/create.err"; then
    sed -E 's/[0-9]{12}/[REDACTED]/g' "$BUILD/create.err" >&2
    exit 2
  fi
  sleep 5
done
[[ "$created" == yes ]] || { echo 'Issuer function was not created' >&2; exit 2; }
aws lambda wait function-active --region "$AWS_REGION" --function-name "$FUNC"
aws lambda create-function-url-config --region "$AWS_REGION" --function-name "$FUNC" --auth-type NONE >/dev/null
aws lambda add-permission --region "$AWS_REGION" --function-name "$FUNC" \
  --statement-id FunctionURLAllowPublicAccess --action lambda:InvokeFunctionUrl \
  --principal '*' --function-url-auth-type NONE >/dev/null
aws lambda add-permission --region "$AWS_REGION" --function-name "$FUNC" \
  --statement-id FunctionURLInvokeAllowPublicAccess --action lambda:InvokeFunction \
  --principal '*' --invoked-via-function-url >/dev/null
ISSUER=$(aws lambda get-function-url-config --region "$AWS_REGION" --function-name "$FUNC" --query FunctionUrl --output text)
ISSUER=${ISSUER%/}
aws lambda update-function-configuration --region "$AWS_REGION" --function-name "$FUNC" \
  --environment "Variables={ISSUER=$ISSUER,MCP_AUDIENCE=$AUDIENCE,BANK_AUDIENCE=$BANK_AUDIENCE,CLIENT_ID=$CLIENT_ID,SIGNING_SECRET_ARN=$SIGNING_ARN,CLIENT_SECRET_ARN=$CLIENT_ARN}" >/dev/null
aws lambda wait function-updated --region "$AWS_REGION" --function-name "$FUNC"

rm -f "$BUILD/signing.pem" "$BUILD/client.secret" "$BUILD/issuer.zip" "$BUILD/trust.json" "$BUILD/secrets-policy.json"
printf '%s\n' "$ISSUER" > "$BUILD/issuer.url"
echo "Classroom issuer ready"
echo "MCP_ISSUER=$ISSUER"
echo "MCP_JWKS_URL=$ISSUER/jwks.json"
echo "MCP_AUDIENCE=$AUDIENCE"