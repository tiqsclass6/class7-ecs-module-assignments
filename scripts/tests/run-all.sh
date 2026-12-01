#!/usr/bin/env bash
# Runs the Lab 01 failure exercises (docs/runbook.md, section 5) in order and prints a summary.
#
#   scripts/tests/run-all.sh --local   # 01 and 02 only: Docker build and run, no AWS calls
#   scripts/tests/run-all.sh           # all four; 02 also runs --aws, 03 and 04 create ECS tasks and an IAM role
#
# Exercises 03 and 04 need scripts/deploy.sh to have run first.
set -uo pipefail

dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_ONLY=0
[[ "${1:-}" == --local ]] && LOCAL_ONLY=1

declare -a names=("01 compile failure" "02 invariant failure" "03 bad image tag" "04 IAM failure")
declare -a scripts=("01-compile-failure.sh" "02-invariant-failure.sh" "03-bad-image-tag.sh" "04-iam-failure.sh")
declare -a args=("" "$( ((LOCAL_ONLY)) || echo --aws )" "" "")
declare -a results=()
overall=0

for i in 0 1 2 3; do
  if (( LOCAL_ONLY && i >= 2 )); then
    results+=("SKIPPED ${names[$i]}")
    continue
  fi
  echo
  echo "============ ${names[$i]} ============"
  # shellcheck disable=SC2086
  if bash "$dir/${scripts[$i]}" ${args[$i]}; then
    results+=("PASSED  ${names[$i]}")
  else
    results+=("FAIL    ${names[$i]}")
    overall=1
  fi
done

echo
echo "============ Summary ============"
printf '  %s\n' "${results[@]}"
exit $overall
