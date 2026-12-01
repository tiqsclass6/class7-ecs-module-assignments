#!/usr/bin/env bash
# Lab 01 failure exercise 1 - compile failure.
#
# Puts a COBOL syntax error (an unterminated string literal) into a scratch copy of the source and
# confirms the Docker build fails at the compile step. The real cobol/hello.cbl is not modified.
#
# Usage: scripts/tests/01-compile-failure.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
trap cleanup_work EXIT

require_docker
setup_work
ctx=$(make_context compile)

# Remove the closing quote from the first DISPLAY literal.
sed "s/display 'SEIR COBOL FINANCIAL BATCH v1'/display 'SEIR COBOL FINANCIAL BATCH v1/" \
  "$REPO_ROOT/cobol/hello.cbl" > "$ctx/cobol/hello.cbl"
grep -q "BATCH v1\$" "$ctx/cobol/hello.cbl" || fail "could not inject the syntax error into the scratch copy"

log="$WORK_DIR/compile-build.log"
echo "Building the broken copy (a failure is expected)..."
if build_image "$ctx" seir-cobol-finance:compile-fail "$log"; then
  tail -n 20 "$log"
  fail "docker build succeeded with a syntax error; the build should have stopped at cobc"
fi
tail -n 12 "$log"

grep -qiE 'error' "$log" || fail "build failed, but the log shows no compiler error"
pass "the Docker build failed at the compile step, before any image was pushed or deployed"
