#!/usr/bin/env bash
# test-pre-push-no-main.sh — a direct push to main is rejected, a branch passes, MAIN_PUSH_OK=1 is a one-off override
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
git init -q --bare "$T/o.git"; git init -q -b main "$T/w"
git -C "$T/w" config user.name t; git -C "$T/w" config user.email t@t
git -C "$T/w" remote add origin "$T/o.git"
echo a >"$T/w/a"; git -C "$T/w" add a; git -C "$T/w" commit -qm a
ln -s "$ROOT/scripts/hooks/pre-push-no-main" "$T/w/.git/hooks/pre-push"
fail() { echo "FAIL $1"; exit 1; }
git -C "$T/w" push -q origin main 2>"$T/err" && fail main_push_blocked
grep -q "is forbidden" "$T/err" || fail main_push_message
git -C "$T/w" push -q origin HEAD:refs/heads/fix-x 2>/dev/null || fail branch_push_allowed
MAIN_PUSH_OK=1 git -C "$T/w" push -q origin main 2>/dev/null || fail override
echo ok 4/4
