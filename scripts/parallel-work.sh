#!/usr/bin/env bash
# parallel-work.sh [repo dir] [hours=48] — what is going on in this repo outside my chat.
# Failure class: two chats work on one task, and the second does not see the first one's open PR and branch.
# Prints open PRs and origin branches with commits in the last N hours that are not merged into the current branch.
# rc=1 if anything is found: the session must read the findings before its first question to a human or its first spec line.
set -u
cd "${1:-.}" || exit 2
hours="${2:-48}"
git rev-parse --git-dir >/dev/null 2>&1 || { echo "not a git repository: $(pwd)"; exit 2; }
git fetch -q origin 2>/dev/null || echo "(fetch failed: looking at what is available locally)"
cur=$(git rev-parse --abbrev-ref HEAD)
since=$(date -d "-${hours} hours" +%s 2>/dev/null || date -v-"${hours}"H +%s)
found=0
echo "== open PRs"
if prs=$(gh pr list --state open --limit 30 --json number,title,headRefName -q '.[] | "#\(.number) \(.headRefName) · \(.title)"' 2>/dev/null); then
  if [ -n "$prs" ]; then echo "$prs"; found=1; else echo "(none)"; fi
else
  echo "(gh unavailable: PRs not checked)"
fi
echo "== origin branches with commits in the last ${hours} h, not merged into ${cur}"
n=0
while IFS='|' read -r ref ts subj; do
  [ "$ref" = "origin/HEAD" ] && continue
  [ "$ref" = "origin/${cur}" ] && continue
  [ "$ts" -ge "$since" ] || continue
  git merge-base --is-ancestor "$ref" HEAD 2>/dev/null && continue
  echo "$ref · $(date -d "@$ts" '+%d.%m %H:%M' 2>/dev/null || date -r "$ts" '+%d.%m %H:%M') · $subj"
  n=$((n + 1))
done < <(git for-each-ref --sort=-committerdate --format='%(refname:short)|%(committerdate:unix)|%(subject)' refs/remotes/origin)
[ "$n" -eq 0 ] && echo "(none)" || found=1
[ "$found" -eq 1 ] && echo "PARALLEL WORK FOUND: read the findings before your first question or spec" && exit 1
echo "no parallel work in sight"
