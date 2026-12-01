#!/usr/bin/env bash
# Lab 01 failure exercise 3 - bad image tag.
#
# Registers a task definition that points at an ECR tag which does not exist, runs it on Fargate, and
# confirms the task never starts the container: the image pull fails. The failure is in the image
# reference, not in the COBOL program, so there is no container exit code and no CloudWatch output.
#
# Requires scripts/deploy.sh to have run (for the VPC, subnet, security group and ECR repository).
# Deregisters the test task definition afterwards. The real seir-cobol-batch family is not touched.
#
# Usage: scripts/tests/03-bad-image-tag.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

TASKDEF=""
cleanup() { deregister_task_definition "$TASKDEF"; cleanup_work; }
trap cleanup EXIT

require aws
load_aws_context

BAD_TAG="no-such-tag-$(date +%s)"
if aws ecr describe-images --repository-name "$REPO" --image-ids imageTag="$BAD_TAG" >/dev/null 2>&1; then
  fail "tag $BAD_TAG exists in ECR; pick another name"
fi
info "Using nonexistent image $REPO:$BAD_TAG"

TASKDEF=$(register_task_definition "$(task_definition_json seir-cobol-badtag-test \
  "$REGISTRY/$REPO:$BAD_TAG" "$ROLE_ARN")")
TASK=$(run_task_until_stopped "$TASKDEF")

IFS=$'\t' read -r status stop_code reason container_reason exit_code <<<"$(task_outcome "$TASK")"
info "lastStatus=$status stopCode=$stop_code exitCode=$exit_code"
info "stoppedReason=$reason"
info "containerReason=$container_reason"

[[ "$status" == STOPPED ]] || fail "task is $status, expected STOPPED"
[[ "$exit_code" == None || -z "$exit_code" ]] || fail "the container ran (exit $exit_code); the pull should have failed first"
grep -qiE 'CannotPullContainerError|manifest unknown|not found' <<<"$reason $container_reason" \
  || fail "stopped reason does not show an image pull failure"

pass "the task stopped before the container ran, because the image $BAD_TAG could not be pulled"
