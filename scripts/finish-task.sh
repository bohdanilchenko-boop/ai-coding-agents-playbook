#!/usr/bin/env bash
# finish-task.sh <repo-dir> "<title>" [base-branch] — executor's last step: commit, push branch, ensure a PR, print its URL last.
# Refuses on main/master. Any failing step exits non-zero.
set -euo pipefail
dir=${1:?usage: finish-task.sh <repo-dir> "<title>"}
title=${2:?usage: finish-task.sh <repo-dir> "<title>"}
base=${3:-}
cd "$dir"
branch=$(git symbolic-ref --short HEAD)
case "$branch" in main|master) echo "finish-task: refusing on $branch — create a branch first" >&2; exit 1;; esac
if [ -n "$(git status --porcelain)" ]; then  # local tool dirs never committed
  git add -A -- . ":(exclude).wrangler" ":(exclude).claude" ":(exclude).agents" ":(exclude).codex" ":(exclude)node_modules"
  git diff --cached --quiet || git commit -q -m "$title"
fi
git push -q -u origin "$branch"
url=$(gh pr view "$branch" --json url -q .url 2>/dev/null || true)
if [ -z "$url" ]; then
  gh pr create --draft --fill --head "$branch" ${base:+--base "$base"} >/dev/null
  url=$(gh pr view "$branch" --json url -q .url)
fi
[ -n "$url" ] || { echo "finish-task: no PR URL" >&2; exit 1; }
echo "$url"
