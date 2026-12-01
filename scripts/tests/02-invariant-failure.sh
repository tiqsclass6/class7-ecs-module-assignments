#!/usr/bin/env bash
# Lab 01 failure exercise 2 - financial invariant failure.
#
# Changes the expected closing balance in a scratch copy so the invariant check fails. Locally, confirms
# the container exits nonzero (return-code 12) and prints INVARIANT FAILED.
#
# With --aws: pushes that image to ECR under a separate tag, runs it on Fargate, and confirms the ECS
# container exit code is nonzero and the failure appears in CloudWatch. Cleans up the test tag and task
# definition afterwards. The lab1 image and the real task definition are not touched.
#
# Usage: scripts/tests/02-invariant-failure.sh [--aws]
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

AWS_MODE=0
case "${1:-}" in
  --aws) AWS_MODE=1 ;;
  "") ;;
  *) fail "unknown option: $1 (usage: $0 [--aws])" ;;
esac

LOCAL_TAG=seir-cobol-finance:invariant-fail
TEST_TAG=lab1-invariant-fail
TASKDEF=""
PUSHED=0

cleanup() {
  deregister_task_definition "$TASKDEF"
  if (( PUSHED )); then
    aws ecr batch-delete-image --repository-name "$REPO" --image-ids imageTag="$TEST_TAG" >/dev/null \
      || warn "could not delete ECR tag $TEST_TAG"
  fi
  cleanup_work
}
trap cleanup EXIT

require_docker
setup_work
ctx=$(make_context invariant)

# The check is "closing-balance not = 12250.00". Expect 12000.00 instead, so the program must fail.
sed 's/not = 12250.00/not = 12000.00/' "$REPO_ROOT/cobol/hello.cbl" > "$ctx/cobol/hello.cbl"
grep -q 'not = 12000.00' "$ctx/cobol/hello.cbl" || fail "could not change the expected balance in the scratch copy"

log="$WORK_DIR/invariant-build.log"
build_image "$ctx" "$LOCAL_TAG" "$log" || { tail -n 20 "$log"; fail "docker build of the modified copy failed"; }

echo "Running the modified image locally (a nonzero exit is expected)..."
code=0
out=$(docker run --rm --platform linux/amd64 "$LOCAL_TAG" 2>&1) || code=$?
echo "$out"
[[ $code -eq 12 ]] || fail "expected exit code 12 from the invariant check, got $code"
grep -q 'INVARIANT FAILED' <<<"$out" || fail "INVARIANT FAILED was not printed"
info "local run: exit $code, INVARIANT FAILED printed"

if (( AWS_MODE )); then
  require aws
  load_aws_context
  require_lab_image

  echo "Pushing the failing image to ECR as $TEST_TAG..."
  aws ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY" >/dev/null
  docker tag "$LOCAL_TAG" "$REGISTRY/$REPO:$TEST_TAG"
  docker push "$REGISTRY/$REPO:$TEST_TAG" >/dev/null
  PUSHED=1

  TASKDEF=$(register_task_definition "$(task_definition_json seir-cobol-invariant-test \
    "$REGISTRY/$REPO:$TEST_TAG" "$ROLE_ARN")")
  TASK=$(run_task_until_stopped "$TASKDEF")

  IFS=$'\t' read -r status stop_code reason _ exit_code <<<"$(task_outcome "$TASK")"
  info "lastStatus=$status stopCode=$stop_code exitCode=$exit_code"
  info "stoppedReason=$reason"
  [[ "$status" == STOPPED ]] || fail "task is $status, expected STOPPED"
  [[ "$exit_code" == 12 ]] || fail "ECS container exit code is $exit_code, expected 12"

  echo "CloudWatch lines for this task:"
  logs=$(task_log_lines "$TASK")
  echo "$logs"
  grep -q 'INVARIANT FAILED' <<<"$logs" || fail "INVARIANT FAILED is not in CloudWatch"
  info "ECS exit code 12, INVARIANT FAILED in CloudWatch"
fi

pass "the invariant check failed the run: nonzero exit, INVARIANT FAILED shown$( (( AWS_MODE )) && echo ' in CloudWatch' )"
