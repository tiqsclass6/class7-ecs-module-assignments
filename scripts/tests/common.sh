#!/usr/bin/env bash
# Shared helpers for the Lab 01 failure exercises (docs/runbook.md, section 5).
# Sourced by the numbered scripts; not meant to be run directly.
#
# Each exercise exits 0 with "PASSED" when the failure happens the way the runbook says it should,
# and exits 1 with "FAIL" otherwise. A failure that is expected is the pass condition.
set -euo pipefail

# Git Bash/MSYS2 rewrites args that start with "/" (e.g. /ecs/seir-cobol-batch) before native aws.exe sees them.
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'

TESTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$TESTS_DIR/../.." && pwd)"
WORK_DIR="$TESTS_DIR/.work"   # scratch space, removed on exit

: "${AWS_REGION:=us-east-1}"
export AWS_REGION AWS_DEFAULT_REGION="$AWS_REGION" AWS_PAGER=""

# Names must match scripts/deploy.sh and terraform/.
REPO=seir-cobol-finance
TAG=lab1
CLUSTER=seir-module3
LOGGROUP=/ecs/seir-cobol-batch
LAB_ROLE=seir-ecs-task-execution-lab
SG_NAME=seir-cobol-no-ingress

pass() { printf 'PASSED: %s\n' "$*"; }
fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }
info() { printf '  %s\n' "$*" >&2; }   # stderr: helpers are called inside $(...) and must return only their value on stdout
warn() { printf 'WARNING: cleanup: %s\n' "$*" >&2; }
require() { command -v "$1" >/dev/null 2>&1 || fail "$1 not found on PATH"; }

setup_work() { rm -rf "$WORK_DIR"; mkdir -p "$WORK_DIR"; }
cleanup_work() { rm -rf "$WORK_DIR"; }

require_docker() {
  require docker
  docker info >/dev/null 2>&1 || fail "Docker daemon not reachable. Start Docker Desktop (Linux containers) and retry."
}

# make_context NAME -> prints a scratch build context containing the real Dockerfile and an empty cobol/ dir.
# The real cobol/hello.cbl is never modified; each exercise writes its own variant into the scratch copy.
make_context() {
  local ctx="$WORK_DIR/$1"
  mkdir -p "$ctx/cobol"
  cp "$REPO_ROOT/Dockerfile" "$ctx/"
  echo "$ctx"
}

# build_image CONTEXT_DIR LOCAL_TAG LOG_FILE -> builds from the context; returns the docker build status.
build_image() {
  (cd "$1" && docker build --platform linux/amd64 --provenance=false -t "$2" .) >"$3" 2>&1
}

# load_aws_context sets ACCOUNT, REGISTRY, ROLE_ARN, VPC, SUBNET and SG for the lab resources.
load_aws_context() {
  require aws
  ACCOUNT=$(aws sts get-caller-identity --query Account --output text) || fail "AWS credentials not working (aws sts get-caller-identity)"
  REGISTRY="$ACCOUNT.dkr.ecr.$AWS_REGION.amazonaws.com"
  ROLE_ARN="arn:aws:iam::$ACCOUNT:role/$LAB_ROLE"
  VPC=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)
  [[ -n "$VPC" && "$VPC" != None ]] || fail "default VPC not found in $AWS_REGION"
  SUBNET=$(aws ec2 describe-subnets --filters "Name=vpc-id,Values=$VPC" --query 'Subnets[0].SubnetId' --output text)
  SG=$(aws ec2 describe-security-groups --filters "Name=vpc-id,Values=$VPC" "Name=group-name,Values=$SG_NAME" \
    --query 'SecurityGroups[0].GroupId' --output text)
  [[ -n "$SG" && "$SG" != None ]] || fail "security group $SG_NAME not found; run scripts/deploy.sh first"
}

# require_lab_image: the lab1 image must already be in ECR (run scripts/deploy.sh first).
require_lab_image() {
  aws ecr describe-images --repository-name "$REPO" --image-ids imageTag="$TAG" >/dev/null 2>&1 \
    || fail "$REPO:$TAG is not in ECR; run scripts/deploy.sh first"
}

# task_definition_json FAMILY IMAGE EXECUTION_ROLE_ARN -> prints the Fargate task definition JSON (same shape as deploy.sh).
task_definition_json() {
  cat <<JSON
{"family":"$1","requiresCompatibilities":["FARGATE"],"networkMode":"awsvpc","cpu":"256","memory":"512","executionRoleArn":"$3","runtimePlatform":{"cpuArchitecture":"X86_64","operatingSystemFamily":"LINUX"},"containerDefinitions":[{"name":"cobol","image":"$2","essential":true,"readonlyRootFilesystem":true,"logConfiguration":{"logDriver":"awslogs","options":{"awslogs-group":"$LOGGROUP","awslogs-region":"$AWS_REGION","awslogs-stream-prefix":"ecs"}}}]}
JSON
}

# register_task_definition JSON -> prints the task definition ARN (revision included).
register_task_definition() {
  aws ecs register-task-definition --cli-input-json "$1" --query 'taskDefinition.taskDefinitionArn' --output text
}

# run_task_until_stopped TASK_DEFINITION_ARN -> prints the stopped task ARN.
run_task_until_stopped() {
  local task
  task=$(aws ecs run-task --cluster "$CLUSTER" --launch-type FARGATE --task-definition "$1" --count 1 \
    --network-configuration "awsvpcConfiguration={subnets=[$SUBNET],securityGroups=[$SG],assignPublicIp=ENABLED}" \
    --query 'tasks[0].taskArn' --output text)
  [[ -n "$task" && "$task" != None ]] || fail "run-task returned no task; check the failures list in: aws ecs run-task ..."
  info "Task: $task"
  info "Waiting for the task to stop..."
  aws ecs wait tasks-stopped --cluster "$CLUSTER" --tasks "$task"
  echo "$task"
}

# task_outcome TASK_ARN -> tab-separated: lastStatus, stopCode, stoppedReason, container reason, container exit code.
# Missing values print as "None".
task_outcome() {
  aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$1" \
    --query 'tasks[0].[lastStatus,stopCode,stoppedReason,containers[0].reason,containers[0].exitCode]' --output text
}

# deregister_task_definition ARN: marks the revision INACTIVE. Warns rather than failing the exercise.
deregister_task_definition() {
  [[ -n "${1:-}" ]] || return 0
  aws ecs deregister-task-definition --task-definition "$1" >/dev/null || warn "could not deregister $1"
}

# task_log_lines TASK_ARN -> prints CloudWatch lines for that task's stream, retrying while ingestion catches up.
task_log_lines() {
  local task_id="${1##*/}" out="" attempt
  for attempt in 1 2 3 4 5 6; do
    out=$(aws logs tail "$LOGGROUP" --log-stream-name-prefix "ecs/cobol/$task_id" --since 30m 2>/dev/null || true)
    if [[ -n "$out" ]]; then break; fi
    sleep 5
  done
  printf '%s\n' "$out"
}
