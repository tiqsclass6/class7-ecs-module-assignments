#!/usr/bin/env bash
# Run the B3 positive authorization smoke (or the OPA-outage variant) as a one-off private Fargate task.
# The classroom-observer client secret is delivered through Secrets Manager (never echoed or logged).
# A temporary read-only inline policy is attached to the smoke execution role and removed on exit.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${AWS_REGION:?}" "${CONFIRM_ACCOUNT_ID:?}"
[[ "${ACK_B3_POSITIVE_SMOKE:-}" == yes ]] || { echo 'ACK_B3_POSITIVE_SMOKE=yes required' >&2; exit 2; }
[[ "$(aws sts get-caller-identity --query Account --output text)" == "$CONFIRM_ACCOUNT_ID" ]] || { echo 'AWS account mismatch' >&2; exit 2; }
MODE=${B3_SMOKE_MODE:-positive}
[[ "$MODE" == positive ]] || { echo 'Only positive mode is automated here' >&2; exit 2; }
B3_STACK=${B3_STACK:-seir-m3-project04-b3}
BASE_STACK=${BASE_STACK:-seir-m3-lab03-gate02}
AUDIENCE=${MCP_AUDIENCE:-https://mcp-auth.seir-b3.internal/mcp}
ISSUER=${MCP_ISSUER:-$(cat .issuer-build/issuer.url)}
[[ -n "$ISSUER" ]] || { echo 'MCP_ISSUER not set' >&2; exit 2; }
winpath() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s\n' "$1"; fi; }
output() { aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$B3_STACK" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue|[0]" --output text; }
res() { aws cloudformation describe-stack-resource --region "$AWS_REGION" --stack-name "$BASE_STACK" --logical-resource-id "$1" --query StackResourceDetail.PhysicalResourceId --output text; }

cluster=$(output ClusterArn); smoke=$(output SmokeTaskArn); sg=$(output ClientSG)
sub_a=$(res PrivateSubnetA); sub_b=$(res PrivateSubnetB)
secret_arn=$(aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id seir/m3/project04/b3/issuer-client --query ARN --output text)
exec_arn=$(aws ecs describe-task-definition --region "$AWS_REGION" --task-definition "$smoke" --query taskDefinition.executionRoleArn --output text)
role=${exec_arn##*/}
work="$PWD/.b4-run/positive"; mkdir -p "$work"
POLICY=B3PositiveSmokeTemp
td_new=""
cleanup() {
  aws iam delete-role-policy --role-name "$role" --policy-name "$POLICY" >/dev/null 2>&1 || true
  [[ -n "$td_new" ]] && aws ecs deregister-task-definition --region "$AWS_REGION" --task-definition "$td_new" >/dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT

python3 - "$secret_arn" "$(winpath "$work/policy.json")" <<'PY'
import json, sys
json.dump({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "secretsmanager:GetSecretValue", "Resource": sys.argv[1]}]}, open(sys.argv[2], "w"))
PY
aws iam put-role-policy --role-name "$role" --policy-name "$POLICY" --policy-document "file://$(winpath "$work/policy.json")"

aws ecs describe-task-definition --region "$AWS_REGION" --task-definition "$smoke" --query taskDefinition --output json > "$work/td.json"
python3 - "$(winpath "$work/td.json")" "$(winpath "$work/td-new.json")" "$ISSUER" "$AUDIENCE" "$secret_arn" <<'PY'
import json, sys
src, dst, issuer, audience, secret = sys.argv[1:]
td = json.load(open(src, encoding="utf-8"))
for k in ("taskDefinitionArn", "revision", "status", "requiresAttributes", "compatibilities", "registeredAt", "registeredBy"):
    td.pop(k, None)
td["family"] = "seir-m3-project04-b3-positive-smoke"
c = td["containerDefinitions"][0]
c["command"] = ["python", "-m", "b3.positive_smoke"]
c["environment"] = c.get("environment", []) + [
    {"name": "ISSUER_TOKEN_URL", "value": issuer.rstrip("/") + "/token"},
    {"name": "ISSUER_CLIENT_ID", "value": "classroom-observer"},
    {"name": "MCP_AUDIENCE", "value": audience},
    {"name": "B3_SMOKE_MODE", "value": "positive"},
]
c["secrets"] = c.get("secrets", []) + [{"name": "ISSUER_CLIENT_SECRET", "valueFrom": secret}]
c["logConfiguration"]["options"]["awslogs-stream-prefix"] = "positive"
json.dump(td, open(dst, "w"))
PY
td_new=$(aws ecs register-task-definition --region "$AWS_REGION" --cli-input-json "file://$(winpath "$work/td-new.json")" --query taskDefinition.taskDefinitionArn --output text)
sleep 10   # IAM propagation for the temporary policy
arn=$(aws ecs run-task --region "$AWS_REGION" --cluster "$cluster" --task-definition "$td_new" --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[$sub_a,$sub_b],securityGroups=[$sg],assignPublicIp=DISABLED}" \
  --query 'tasks[0].taskArn' --output text)
[[ -n "$arn" && "$arn" != None ]] || { echo 'RunTask failed' >&2; exit 2; }
aws ecs wait tasks-stopped --region "$AWS_REGION" --cluster "$cluster" --tasks "$arn"
code=$(aws ecs describe-tasks --region "$AWS_REGION" --cluster "$cluster" --tasks "$arn" --query 'tasks[0].containers[0].exitCode' --output text)
group=$(aws ecs describe-task-definition --region "$AWS_REGION" --task-definition "$td_new" --query 'taskDefinition.containerDefinitions[0].logConfiguration.options."awslogs-group"' --output text)
sleep 5
aws logs get-log-events --region "$AWS_REGION" --log-group-name "$group" --log-stream-name "positive/smoke/${arn##*/}" --query 'events[].message' --output text | tr '\t' '\n'
[[ "$code" == 0 ]] || { echo "Positive smoke failed exitCode=$code" >&2; exit 3; }
echo 'B3 positive smoke task exited zero'
