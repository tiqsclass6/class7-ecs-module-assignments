#!/usr/bin/env bash
# SEIR Module 3 / Lab 01 - provision, build, push, run, and report on the COBOL batch task.
# Idempotent: safe to re-run. Do not combine with the terraform/ path in the same account.
set -euo pipefail
# Run from the repo root so the build context (".") and relative paths resolve, wherever this is invoked from.
cd "$(dirname "${BASH_SOURCE[0]}")/.."

# Git Bash/MSYS2 on Windows rewrites args starting with "/" (e.g. /ecs/seir-cobol-batch) into
# Windows paths before native aws.exe sees them. No-ops on Linux/macOS.
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'

: "${AWS_REGION:=us-east-1}"
export AWS_REGION AWS_DEFAULT_REGION="$AWS_REGION" AWS_PAGER=""

REPO=seir-cobol-finance
TAG=lab1
CLUSTER=seir-module3
FAMILY=seir-cobol-batch
LOGGROUP=/ecs/seir-cobol-batch
ROLE=seir-ecs-task-execution-lab
SG_NAME=seir-cobol-no-ingress

step() { printf '\n==> %s\n' "$*"; }
die()  { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------- preflight
step "Preflight checks (region: $AWS_REGION)"
command -v aws    >/dev/null || die 'AWS CLI missing'
command -v docker >/dev/null || die 'Docker missing'
docker info >/dev/null 2>&1  || die 'Docker daemon is not reachable. Start Docker Desktop (Linux containers) and retry.'
ACCOUNT=$(aws sts get-caller-identity --query Account --output text) \
  || die 'AWS credentials not working (aws sts get-caller-identity failed)'

REGISTRY="${ACCOUNT}.dkr.ecr.${AWS_REGION}.amazonaws.com"
IMAGE="${REGISTRY}/${REPO}:${TAG}"

VPC=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)
[[ -n "$VPC" && "$VPC" != None ]] || die 'Default VPC not found. Use a dedicated lab VPC, or create a default VPC only if your lab policy permits.'
SUBNET=$(aws ec2 describe-subnets --filters "Name=vpc-id,Values=${VPC}" --query 'Subnets[0].SubnetId' --output text)
[[ -n "$SUBNET" && "$SUBNET" != None ]] || die 'No subnet found in the default VPC'

# ---------------------------------------------------------------- build + local test (before touching AWS)
step "Building image and running it locally"
docker build --platform linux/amd64 --provenance=false -t "${REPO}:${TAG}" .
docker run --rm --platform linux/amd64 "${REPO}:${TAG}" || die 'Local run exited nonzero. Not deploying.'

# ---------------------------------------------------------------- infrastructure
step "Provisioning lab resources"

SG=$(aws ec2 describe-security-groups --filters "Name=vpc-id,Values=${VPC}" "Name=group-name,Values=${SG_NAME}" --query 'SecurityGroups[0].GroupId' --output text)
if [[ "$SG" == None ]]; then
  SG=$(aws ec2 create-security-group --group-name "$SG_NAME" --description 'SEIR COBOL lab outbound only' --vpc-id "$VPC" --query GroupId --output text)
fi

if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  TRUST='{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
  aws iam create-role --role-name "$ROLE" --assume-role-policy-document "$TRUST" >/dev/null
  echo 'IAM role created; waiting for IAM propagation.'
  sleep 15
fi
aws iam attach-role-policy --role-name "$ROLE" --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy

aws ecr describe-repositories --repository-names "$REPO" >/dev/null 2>&1 \
  || aws ecr create-repository --repository-name "$REPO" --image-scanning-configuration scanOnPush=true >/dev/null

aws ecs describe-clusters --clusters "$CLUSTER" --query 'clusters[0].status' --output text | grep -qx ACTIVE \
  || aws ecs create-cluster --cluster-name "$CLUSTER" >/dev/null

# Tolerate only "already exists"; any other failure must surface here, not later as a task error.
if ! OUT=$(aws logs create-log-group --log-group-name "$LOGGROUP" 2>&1); then
  grep -q ResourceAlreadyExistsException <<<"$OUT" || die "Creating log group failed: $OUT"
fi
aws logs put-retention-policy --log-group-name "$LOGGROUP" --retention-in-days 7

# ---------------------------------------------------------------- push
step "Pushing ${IMAGE}"
aws ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY"
docker tag "${REPO}:${TAG}" "$IMAGE"
docker push "$IMAGE"

# ---------------------------------------------------------------- run
step "Registering task definition and running the task"
TASKDEF=$(cat <<JSON
{"family":"${FAMILY}","requiresCompatibilities":["FARGATE"],"networkMode":"awsvpc","cpu":"256","memory":"512","executionRoleArn":"arn:aws:iam::${ACCOUNT}:role/${ROLE}","runtimePlatform":{"cpuArchitecture":"X86_64","operatingSystemFamily":"LINUX"},"containerDefinitions":[{"name":"cobol","image":"${IMAGE}","essential":true,"readonlyRootFilesystem":true,"logConfiguration":{"logDriver":"awslogs","options":{"awslogs-group":"${LOGGROUP}","awslogs-region":"${AWS_REGION}","awslogs-stream-prefix":"ecs"}}}]}
JSON
)
aws ecs register-task-definition --cli-input-json "$TASKDEF" >/dev/null

TASK=$(aws ecs run-task --cluster "$CLUSTER" --launch-type FARGATE --task-definition "$FAMILY" --count 1 \
  --network-configuration "awsvpcConfiguration={subnets=[${SUBNET}],securityGroups=[${SG}],assignPublicIp=ENABLED}" \
  --query 'tasks[0].taskArn' --output text)
[[ -n "$TASK" && "$TASK" != None ]] || die 'Task launch failed; check ECS run-task output'
TASK_ID=${TASK##*/}
echo "Task: $TASK"
echo 'Waiting for the task to stop...'
aws ecs wait tasks-stopped --cluster "$CLUSTER" --tasks "$TASK"

# ---------------------------------------------------------------- report
step "Results"
IFS=$'\t' read -r EXIT REASON < <(aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$TASK" \
  --query 'tasks[0].[containers[0].exitCode,stoppedReason]' --output text)
echo "Exit code: $EXIT; stopped reason: $REASON"

sleep 5   # let CloudWatch Logs ingest the final lines
aws logs tail "$LOGGROUP" --log-stream-name-prefix "ecs/cobol/${TASK_ID}" --since 20m || true

[[ "$EXIT" == 0 ]] || die "Task did not exit 0 (exit code: $EXIT)"
echo; echo 'SUCCESS: task exited 0.'
