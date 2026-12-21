#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${AWS_REGION:?}" "${CONFIRM_ACCOUNT_ID:?}" "${IMAGE_URI:?must be immutable ECR URI @sha256}" "${VPC_ID:?}" "${PRIVATE_SUBNET_A:?}" "${PRIVATE_SUBNET_B:?}" "${ECS_CLUSTER_ARN:?}"
: "${GATEWAY_SECURITY_GROUP_ID:?}" "${TLS_SECRET_ARN:?}" "${ISSUER_CLIENT_SECRET_ARN:?}"
: "${D2_CREWAI_SECRET_ARN:?}" "${D2_LANGGRAPH_SECRET_ARN:?}" "${MODEL_API_SECRET_ARN:?}"
: "${MCP_ISSUER:?}" "${MCP_AUDIENCE:?}" "${MCP_JWKS_URL:?}"
[[ "${ACK_C4_COSTS:-}" == yes ]] || { echo 'ACK_C4_COSTS=yes required' >&2; exit 2; }
[[ "$IMAGE_URI" == *@sha256:* ]] || { echo 'IMAGE_URI must be pinned by digest' >&2; exit 2; }
actual=$(aws sts get-caller-identity --query Account --output text)
[[ "$actual" == "$CONFIRM_ACCOUNT_ID" ]] || { echo 'Wrong AWS account' >&2; exit 2; }
stack=${C4_STACK:-seir-m3-project04-c4}
if aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$stack" >/dev/null 2>&1; then
  echo 'Stack exists; refuse implicit overwrite of persistent workflow RDS' >&2; exit 2
fi
aws cloudformation validate-template --region "$AWS_REGION" --template-body file://infra/c4.yaml >/dev/null
aws cloudformation deploy --region "$AWS_REGION" --stack-name "$stack" --template-file infra/c4.yaml \
  --capabilities CAPABILITY_IAM --parameter-overrides \
  "VpcId=$VPC_ID" "PrivateSubnetA=$PRIVATE_SUBNET_A" "PrivateSubnetB=$PRIVATE_SUBNET_B" \
  "ClusterArn=$ECS_CLUSTER_ARN" "ImageUri=$IMAGE_URI" \
  "GatewaySecurityGroupId=$GATEWAY_SECURITY_GROUP_ID" "TlsSecretArn=$TLS_SECRET_ARN" \
  "IssuerClientSecretArn=$ISSUER_CLIENT_SECRET_ARN" \
  "D2CrewaiSecretArn=$D2_CREWAI_SECRET_ARN" "D2LanggraphSecretArn=$D2_LANGGRAPH_SECRET_ARN" \
  "ModelApiSecretArn=$MODEL_API_SECRET_ARN" \
  "McpIssuer=$MCP_ISSUER" "McpAudience=$MCP_AUDIENCE" "McpJwksUrl=$MCP_JWKS_URL"
echo 'Stack created. First run scripts/run_task.sh provision, then migrate.'
