#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${AWS_REGION:?}" "${CONFIRM_ACCOUNT_ID:?}" "${IMAGE_URI:?}" "${GATEWAY_SECURITY_GROUP_ID:?}"
: "${TLS_SECRET_ARN:?}" "${ISSUER_CLIENT_SECRET_ARN:?}" "${REVIEWER_CLIENT_SECRET_ARN:?}"
: "${MCP_ISSUER:?}" "${MCP_AUDIENCE:?}" "${MCP_JWKS_URL:?}"
[[ "${ACK_C4_COSTS:-}" == yes ]] || { echo 'ACK_C4_COSTS=yes required' >&2; exit 2; }
[[ "$IMAGE_URI" == *@sha256:* ]] || { echo 'IMAGE_URI must be pinned by digest' >&2; exit 2; }
actual=$(aws sts get-caller-identity --query Account --output text)
[[ "$actual" == "$CONFIRM_ACCOUNT_ID" ]] || { echo 'Wrong AWS account' >&2; exit 2; }
stack=${C4_STACK:-seir-m3-project04-c4}
aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$stack" >/dev/null
param() {
  aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$stack" \
    --query "Stacks[0].Parameters[?ParameterKey=='$1'].ParameterValue|[0]" --output text
}
aws cloudformation validate-template --region "$AWS_REGION" --template-body file://infra/c4.yaml >/dev/null
change="c4-open-items-$(date -u +%Y%m%d%H%M%S)"
aws cloudformation create-change-set --region "$AWS_REGION" --stack-name "$stack" --change-set-name "$change" \
  --template-body file://infra/c4.yaml --capabilities CAPABILITY_IAM --parameters \
  "ParameterKey=VpcId,ParameterValue=$(param VpcId)" \
  "ParameterKey=PrivateSubnetA,ParameterValue=$(param PrivateSubnetA)" \
  "ParameterKey=PrivateSubnetB,ParameterValue=$(param PrivateSubnetB)" \
  "ParameterKey=ClusterArn,ParameterValue=$(param ClusterArn)" \
  "ParameterKey=ImageUri,ParameterValue=$IMAGE_URI" \
  "ParameterKey=DatabaseInstanceClass,ParameterValue=$(param DatabaseInstanceClass)" \
  "ParameterKey=D2CrewaiSecretArn,ParameterValue=$(param D2CrewaiSecretArn)" \
  "ParameterKey=D2LanggraphSecretArn,ParameterValue=$(param D2LanggraphSecretArn)" \
  "ParameterKey=ModelApiSecretArn,ParameterValue=$(param ModelApiSecretArn)" \
  "ParameterKey=GatewaySecurityGroupId,ParameterValue=$GATEWAY_SECURITY_GROUP_ID" \
  "ParameterKey=TlsSecretArn,ParameterValue=$TLS_SECRET_ARN" \
  "ParameterKey=IssuerClientSecretArn,ParameterValue=$ISSUER_CLIENT_SECRET_ARN" \
  "ParameterKey=ReviewerClientSecretArn,ParameterValue=$REVIEWER_CLIENT_SECRET_ARN" \
  "ParameterKey=McpIssuer,ParameterValue=$MCP_ISSUER" \
  "ParameterKey=McpAudience,ParameterValue=$MCP_AUDIENCE" \
  "ParameterKey=McpJwksUrl,ParameterValue=$MCP_JWKS_URL" >/dev/null
aws cloudformation wait change-set-create-complete --region "$AWS_REGION" --stack-name "$stack" --change-set-name "$change"
if aws cloudformation describe-change-set --region "$AWS_REGION" --stack-name "$stack" --change-set-name "$change" \
  --query "Changes[?ResourceChange.LogicalResourceId=='WorkflowDB'].ResourceChange.Replacement" --output text | grep -Eq 'True|Conditional'; then
  echo 'Refusing C4 update because the workflow database would be replaced' >&2
  exit 3
fi
aws cloudformation execute-change-set --region "$AWS_REGION" --stack-name "$stack" --change-set-name "$change"
aws cloudformation wait stack-update-complete --region "$AWS_REGION" --stack-name "$stack"
echo 'C4 stack update completed without replacing the workflow database.'
