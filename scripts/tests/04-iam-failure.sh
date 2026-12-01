#!/usr/bin/env bash
# Lab 01 failure exercise 4 - IAM failure.
#
# Creates a throwaway task execution role with the same trust policy as the lab role but WITHOUT
# AmazonECSTaskExecutionRolePolicy. It then runs the real lab1 image with that role and confirms
# the task cannot pull the image (ECR access is denied). The shared role seir-ecs-task-execution-lab
# is never modified.
#
# The throwaway role and task definition are deleted on exit. The script refuses to run if a role
# with the test name already exists, so it never deletes something it didn't create.
#
# Requires scripts/deploy.sh to have run (for the lab1 image, VPC, subnet and security group).
# Usage: scripts/tests/04-iam-failure.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

IAM_ROLE=seir-ecs-exec-noperm-test
TASKDEF=""
ROLE_CREATED=0

cleanup() {
  deregister_task_definition "$TASKDEF"
  if (( ROLE_CREATED )); then
    aws iam delete-role --role-name "$IAM_ROLE" >/dev/null || warn "could not delete role $IAM_ROLE; delete it manually"
  fi
  cleanup_work
}
trap cleanup EXIT

require aws
load_aws_context
require_lab_image

if aws iam get-role --role-name "$IAM_ROLE" >/dev/null 2>&1; then
  fail "role $IAM_ROLE already exists; delete it first so this script does not reuse or remove it by accident"
fi

TRUST='{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
aws iam create-role --role-name "$IAM_ROLE" --assume-role-policy-document "$TRUST" >/dev/null
ROLE_CREATED=1
info "Created $IAM_ROLE with no permission policies attached; waiting for IAM propagation..."
sleep 15

TEST_ROLE_ARN=$(aws iam get-role --role-name "$IAM_ROLE" --query Role.Arn --output text)
TASKDEF=$(register_task_definition "$(task_definition_json seir-cobol-noiam-test \
  "$REGISTRY/$REPO:$TAG" "$TEST_ROLE_ARN")")
TASK=$(run_task_until_stopped "$TASKDEF")

IFS=$'\t' read -r status stop_code reason container_reason exit_code <<<"$(task_outcome "$TASK")"
info "lastStatus=$status stopCode=$stop_code exitCode=$exit_code"
info "stoppedReason=$reason"
info "containerReason=$container_reason"

[[ "$status" == STOPPED ]] || fail "task is $status, expected STOPPED"
[[ "$exit_code" == None || -z "$exit_code" ]] || fail "the container ran (exit $exit_code); the image pull should have been denied"
grep -qiE 'ResourceInitializationError|CannotPullContainerError|AccessDenied|not authorized' \
  <<<"$reason $container_reason" || fail "stopped reason does not show an ECR access failure"

pass "the task could not pull $REPO:$TAG without the image-pull permission; the container never started"
