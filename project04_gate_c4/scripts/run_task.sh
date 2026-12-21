#!/usr/bin/env bash
set -euo pipefail
: "${AWS_REGION:?}" "${CONFIRM_ACCOUNT_ID:?}" "${ECS_CLUSTER_ARN:?}" "${PRIVATE_SUBNET_A:?}" "${TASK_SG:?set from CloudFormation output}"
actual=$(aws sts get-caller-identity --query Account --output text)
[[ "$actual" == "$CONFIRM_ACCOUNT_ID" ]] || { echo 'Wrong AWS account' >&2; exit 2; }
[[ $# -ge 1 ]] || { echo 'Usage: run_task.sh provision|migrate|start|inspect|resume|emit [args...]' >&2; exit 2; }
mode=$1; shift
case "$mode" in
 provision) task_key=ProvisionTask; args=(workflows.bootstrap) ;;
 migrate) task_key=IncidentTask; args=(workflows.pg_cli migrate) ;;
 start|inspect|resume|emit) task_key=IncidentTask; args=(workflows.pg_cli "$mode" "$@") ;;
 *) echo 'Unknown mode' >&2; exit 2;;
esac
if [[ "$mode" == resume ]]; then
  [[ -n "${REVIEWER_TOKEN:-}" ]] || { echo 'REVIEWER_TOKEN is required for resume' >&2; exit 2; }
fi
stack=${C4_STACK:-seir-m3-project04-c4}
task=$(aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$stack" \
  --query "Stacks[0].Outputs[?OutputKey=='$task_key'].OutputValue|[0]" --output text)
[[ "$task" != None && -n "$task" ]] || { echo 'Stack output missing' >&2; exit 2; }
# Supply command and the reviewer token as JSON. The token stays out of the command line.
override_file=$(mktemp)
trap 'rm -f "$override_file"' EXIT
python3 - "$override_file" "${args[@]}" <<'PY'
import json, os, sys
path = sys.argv[1]
override = {"containerOverrides": [{"name": "incident", "command": ["python", "-m", *sys.argv[2:]]}]}
token = os.environ.get("REVIEWER_TOKEN", "")
if token:
    override["containerOverrides"][0]["environment"] = [{"name": "REVIEWER_TOKEN", "value": token}]
with open(path, "w", encoding="utf-8") as handle:
    json.dump(override, handle)
PY
if command -v cygpath >/dev/null 2>&1; then
  override_arg="file://$(cygpath -w "$override_file")"
else
  override_arg="file://$override_file"
fi
arn=$(aws ecs run-task --region "$AWS_REGION" --cluster "$ECS_CLUSTER_ARN" \
 --task-definition "$task" --launch-type FARGATE --count 1 \
 --network-configuration "awsvpcConfiguration={subnets=[$PRIVATE_SUBNET_A],securityGroups=[$TASK_SG],assignPublicIp=DISABLED}" \
 --overrides "$override_arg" --query 'tasks[0].taskArn' --output text)
[[ "$arn" != None && -n "$arn" ]] || { echo 'ECS RunTask failed' >&2; exit 1; }
aws ecs wait tasks-stopped --region "$AWS_REGION" --cluster "$ECS_CLUSTER_ARN" --tasks "$arn"
code=$(aws ecs describe-tasks --region "$AWS_REGION" --cluster "$ECS_CLUSTER_ARN" --tasks "$arn" \
 --query 'tasks[0].containers[0].exitCode' --output text)
printf 'Task: %s\nExit code: %s\n' "$arn" "$code"
[[ "$code" == 0 ]] || exit 1
