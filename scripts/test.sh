#!/usr/bin/env bash
# Runs every harness self-test. Exit 0 only when all of them pass.
#   bash scripts/test.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/tests" || exit 2
fail=0
for t in test-*.sh test-*.py; do
  case "$t" in *.sh) cmd=bash ;; *) cmd=python3 ;; esac
  if out=$($cmd "$t" 2>&1); then
    printf 'ok    %s\n' "$t"
  else
    printf 'FAIL  %s\n' "$t"
    printf '%s\n' "$out" | tail -15 | sed 's/^/      /'
    fail=1
  fi
done
for f in ../*.sh ../hooks/pre-tool-guard.sh ../hooks/pre-push-no-main; do
  bash -n "$f" || { echo "FAIL  syntax: $f"; fail=1; }
done
[ "$fail" -eq 0 ] && echo "All harness tests passed."
exit "$fail"
