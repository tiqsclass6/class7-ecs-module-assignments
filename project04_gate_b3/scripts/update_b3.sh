#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${AWS_REGION:?}" "${CONFIRM_ACCOUNT_ID:?}" "${IMAGE_TAG:?}"
[[ "${ACK_B3_PRIVATE_ONLY:-}" == yes ]] || { echo 'ACK_B3_PRIVATE_ONLY=yes required' >&2; exit 2; }
[[ "${ACK_SYNTHETIC_ONLY:-}" == yes ]] || { echo 'ACK_SYNTHETIC_ONLY=yes required' >&2; exit 2; }
actual=$(aws sts get-caller-identity --query Account --output text)
[[ "$actual" == "$CONFIRM_ACCOUNT_ID" ]] || { echo 'AWS account mismatch' >&2; exit 2; }
B3_STACK=${B3_STACK:-seir-m3-project04-b3}
GATEWAY_SECRET=${GATEWAY_SECRET_NAME:-seir/m3/project04/b3/gateway-client}
aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$B3_STACK" >/dev/null
GATEWAY_ARN=$(aws secretsmanager describe-secret --region "$AWS_REGION" --secret-id "$GATEWAY_SECRET" --query ARN --output text)
param() {
  aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$B3_STACK" \
    --query "Stacks[0].Parameters[?ParameterKey=='$1'].ParameterValue|[0]" --output text
}
aws cloudformation validate-template --region "$AWS_REGION" --template-body file://infra/b3.yaml >/dev/null
reg="$actual.dkr.ecr.$AWS_REGION.amazonaws.com"
aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$reg" >/dev/null
for component in gateway bank; do
  repo="seir-m3-project04-b3-$component"
  if aws ecr describe-images --region "$AWS_REGION" --repository-name "$repo" --image-ids imageTag="$IMAGE_TAG" >/dev/null 2>&1; then
    echo "ECR tag $IMAGE_TAG already exists for $repo" >&2
    exit 2
  fi
  docker build --platform linux/amd64 -f "Dockerfile.$component" -t "$reg/$repo:$IMAGE_TAG" .
  docker push "$reg/$repo:$IMAGE_TAG"
done
image() {
  local repo="seir-m3-project04-b3-$1"
  local sha
  sha=$(aws ecr describe-images --region "$AWS_REGION" --repository-name "$repo" --image-ids imageTag="$IMAGE_TAG" --query 'imageDetails[0].imageDigest' --output text)
  printf '%s/%s@%s' "$reg" "$repo" "$sha"
}
aws cloudformation deploy --region "$AWS_REGION" --stack-name "$B3_STACK" --template-file infra/b3.yaml \
  --capabilities CAPABILITY_IAM --parameter-overrides \
  "VpcId=$(param VpcId)" "PrivateSubnetA=$(param PrivateSubnetA)" "PrivateSubnetB=$(param PrivateSubnetB)" \
  "ClusterArn=$(param ClusterArn)" "DatabaseEndpoint=$(param DatabaseEndpoint)" \
  "DatabaseSecurityGroupId=$(param DatabaseSecurityGroupId)" "ReaderSecretArn=$(param ReaderSecretArn)" \
  "SharedTokenArn=$(param SharedTokenArn)" "CursorSecretArn=$(param CursorSecretArn)" \
  "TlsSecretArn=$(param TlsSecretArn)" "GatewayImage=$(image gateway)" "BankImage=$(image bank)" \
  "OpaImage=$(param OpaImage)" "McpIssuer=$(param McpIssuer)" "McpAudience=$(param McpAudience)" \
  "McpJwksUrl=$(param McpJwksUrl)" "BankAudience=https://bank.seir-b3.internal/bank-read" \
  "GatewayClientSecretArn=$GATEWAY_ARN" "D2JwtSecretArn=$(param D2JwtSecretArn)" \
  "D2OpaSecretArn=$(param D2OpaSecretArn)" "D2McpSecretArn=$(param D2McpSecretArn)"
cluster=$(aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$B3_STACK" --query "Stacks[0].Outputs[?OutputKey=='ClusterArn'].OutputValue|[0]" --output text)
gateway=$(aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$B3_STACK" --query "Stacks[0].Outputs[?OutputKey=='GatewayServiceName'].OutputValue|[0]" --output text)
bank=$(aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$B3_STACK" --query "Stacks[0].Outputs[?OutputKey=='BankServiceName'].OutputValue|[0]" --output text)
aws ecs wait services-stable --region "$AWS_REGION" --cluster "$cluster" --services "$gateway" "$bank"
echo 'B3 gateway and bank update is stable.'
