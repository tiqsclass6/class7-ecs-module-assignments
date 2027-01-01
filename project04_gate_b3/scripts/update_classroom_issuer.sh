#!/usr/bin/env bash
# Update the existing classroom issuer for gateway token exchange and reviewer tokens.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${AWS_REGION:?}" "${CONFIRM_ACCOUNT_ID:?}"
[[ "${ACK_B3_CLASSROOM_ISSUER:-}" == yes ]] || { echo 'ACK_B3_CLASSROOM_ISSUER=yes required' >&2; exit 2; }
actual=$(aws sts get-caller-identity --query Account --output text)
[[ "$actual" == "$CONFIRM_ACCOUNT_ID" ]] || { echo 'AWS account mismatch' >&2; exit 2; }

FUNC=seir-m3-project04-b3-issuer
ROLE=seir-m3-project04-b3-issuer
GATEWAY_SECRET=seir/m3/project04/b3/gateway-client
REVIEWER_SECRET=seir/m3/project04/b3/reviewer-client
BANK_AUDIENCE=${BANK_AUDIENCE:-https://bank.seir-b3.internal/bank-read}
REVIEW_AUDIENCE=${REVIEW_AUDIENCE:-https://mcp-auth.seir-b3.internal/review}
BUILD="$PWD/.issuer-build"
winpath() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s\n' "$1"; fi; }

aws lambda get-function --region "$AWS_REGION" --function-name "$FUNC" >/dev/null
mkdir -p "$BUILD"
ensure_secret() {
  local name=$1
  if aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id "$name" >/dev/null 2>&1; then
    return 0
  fi
  local tmp="$BUILD/$(basename "$name").secret"
  umask 077
  openssl rand -hex 32 | tr -d '\r\n' > "$tmp"
  [[ -s "$tmp" ]] || { echo 'Client secret was not created' >&2; exit 2; }
  aws secretsmanager create-secret --region "$AWS_REGION" --name "$name" \
    --secret-string "file://$(winpath "$tmp")" --query ARN --output text >/dev/null
  rm -f "$tmp"
}
ensure_secret "$GATEWAY_SECRET"
ensure_secret "$REVIEWER_SECRET"
GATEWAY_ARN=$(aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id "$GATEWAY_SECRET" --query ARN --output text)
REVIEWER_ARN=$(aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id "$REVIEWER_SECRET" --query ARN --output text)
SIGNING_ARN=$(aws lambda get-function-configuration --region "$AWS_REGION" --function-name "$FUNC" --query 'Environment.Variables.SIGNING_SECRET_ARN' --output text)
CLIENT_ARN=$(aws lambda get-function-configuration --region "$AWS_REGION" --function-name "$FUNC" --query 'Environment.Variables.CLIENT_SECRET_ARN' --output text)
ISSUER=$(aws lambda get-function-configuration --region "$AWS_REGION" --function-name "$FUNC" --query 'Environment.Variables.ISSUER' --output text)
AUDIENCE=$(aws lambda get-function-configuration --region "$AWS_REGION" --function-name "$FUNC" --query 'Environment.Variables.MCP_AUDIENCE' --output text)
CLIENT_ID=$(aws lambda get-function-configuration --region "$AWS_REGION" --function-name "$FUNC" --query 'Environment.Variables.CLIENT_ID' --output text)

python3 - "$SIGNING_ARN" "$CLIENT_ARN" "$GATEWAY_ARN" "$REVIEWER_ARN" "$(winpath "$BUILD/secrets-policy.json")" <<'PY'
import json, sys
signing, client, gateway, reviewer, path = sys.argv[1:]
doc = {
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": "secretsmanager:GetSecretValue",
    "Resource": [signing, client, gateway, reviewer]
  }]
}
open(path, "w", encoding="utf-8").write(json.dumps(doc))
PY
aws iam put-role-policy --role-name "$ROLE" --policy-name ReadIssuerSecrets \
  --policy-document "file://$(winpath "$BUILD/secrets-policy.json")"

rm -rf "$BUILD/package"
mkdir -p "$BUILD/package"
MSYS_NO_PATHCONV=1 docker run --rm --entrypoint /bin/bash \
  -v "$(winpath "$BUILD/package"):/out" \
  public.ecr.aws/lambda/python:3.12 \
  -lc 'pip install -q --root-user-action=ignore --upgrade pip && pip install -q --no-cache-dir --root-user-action=ignore -t /out "PyJWT>=2.9,<3" "cryptography>=42,<46" && chmod -R a+rX /out'
cp issuer/handler.py "$BUILD/package/handler.py"
python3 - "$(winpath "$BUILD/package")" "$(winpath "$BUILD/issuer.zip")" <<'PY'
import pathlib, sys, zipfile
root = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as archive:
    for path in root.rglob("*"):
        if path.is_file():
            archive.write(path, path.relative_to(root).as_posix())
PY
aws lambda update-function-code --region "$AWS_REGION" --function-name "$FUNC" \
  --zip-file "fileb://$(winpath "$BUILD/issuer.zip")" >/dev/null
aws lambda wait function-updated --region "$AWS_REGION" --function-name "$FUNC"
python3 - "$ISSUER" "$AUDIENCE" "$BANK_AUDIENCE" "$REVIEW_AUDIENCE" "$CLIENT_ID" "$SIGNING_ARN" "$CLIENT_ARN" "$GATEWAY_ARN" "$REVIEWER_ARN" "$(winpath "$BUILD/env.json")" <<'PY'
import json, sys
issuer, audience, bank, review, client_id, signing, client, gateway, reviewer, path = sys.argv[1:]
doc = {"Variables": {
  "ISSUER": issuer,
  "MCP_AUDIENCE": audience,
  "BANK_AUDIENCE": bank,
  "REVIEW_AUDIENCE": review,
  "CLIENT_ID": client_id,
  "GATEWAY_CLIENT_ID": "classroom-gateway",
  "REVIEWER_CLIENT_ID": "classroom-reviewer",
  "SIGNING_SECRET_ARN": signing,
  "CLIENT_SECRET_ARN": client,
  "GATEWAY_CLIENT_SECRET_ARN": gateway,
  "REVIEWER_CLIENT_SECRET_ARN": reviewer,
}}
open(path, "w", encoding="utf-8").write(json.dumps(doc))
PY
aws lambda update-function-configuration --region "$AWS_REGION" --function-name "$FUNC" \
  --environment "file://$(winpath "$BUILD/env.json")" >/dev/null
aws lambda wait function-updated --region "$AWS_REGION" --function-name "$FUNC"
rm -rf "$BUILD/package" "$BUILD/issuer.zip" "$BUILD/secrets-policy.json" "$BUILD/env.json"
echo 'Classroom issuer updated for bank token exchange and reviewer tokens.'
