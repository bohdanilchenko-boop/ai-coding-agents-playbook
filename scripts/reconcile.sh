#!/usr/bin/env bash
# Recovery & Reconciliation (rules/workflow.md §9.1). Usage: reconcile.sh [--fix] <repo>...
# Reports:
#   UNCOMMITTED          uncommitted work in any worktree (finished rules and docs get lost this way)
#   UNPUSHED             local commits in a feature branch with no push/PR
#   SCHEDULE-NO-ARCHIVE  a scheduled task whose prompt never archives its own session (empty sessions pile up)
# --fix: push the feature branch and open a draft PR (GitHub only).
# Never pushes main/master and never pushes a branch with uncommitted changes.
# Skip list: context/reconcile-ignore.txt, lines "<repo path relative to $HOME> <branch>".
set -uo pipefail
ignore="$(cd "$(dirname "$0")/.." && pwd)/context/reconcile-ignore.txt"
fix=0; [[ ${1:-} == --fix ]] && { fix=1; shift; }
for repo in "$@"; do
  git -C "$repo" fetch -q origin 2>/dev/null
  git -C "$repo" worktree list --porcelain | awk '/^worktree/{w=$2}/^branch/{sub("refs/heads/","",$2);print w"\t"$2}' |
  while IFS=$'\t' read -r wt br; do
    n=$(git -C "$wt" status --porcelain 2>/dev/null | grep -vE '(node_modules|\.claude/|\.wrangler/|\.agents/|\.codex/|\.DS_Store)' | wc -l | tr -d ' ')
    [[ $n -gt 0 ]] && echo "UNCOMMITTED $repo $br files=$n"
  done
  git -C "$repo" worktree list --porcelain | awk '/^worktree/{w=$2}/^branch/{sub("refs/heads/","",$2);print w"\t"$2}' |
  while IFS=$'\t' read -r wt br; do
    [[ $br == main || $br == master ]] && continue
    grep -qxF "${repo#"$HOME"/} $br" "$ignore" 2>/dev/null && continue
    if git -C "$repo" rev-parse -q --verify "origin/$br" >/dev/null; then
      ahead=$(git -C "$repo" rev-list --count "origin/$br..$br")
    else
      ahead=$(git -C "$repo" rev-list --count "origin/main..$br" 2>/dev/null || echo 0)
    fi
    [[ $ahead -gt 0 ]] || continue
    dirty=$(git -C "$wt" status --porcelain | wc -l | tr -d ' ')
    echo "UNPUSHED $repo $br ahead=$ahead dirty=$dirty"
    [[ $fix == 1 && $dirty == 0 ]] || continue
    git -C "$repo" push -q -u origin "$br" && echo "  pushed $br"
    if git -C "$repo" remote get-url origin | grep -q github.com; then
      gh pr view "$br" -R "$(git -C "$repo" remote get-url origin)" >/dev/null 2>&1 \
        || (cd "$wt" && gh pr create --draft --fill --head "$br" && echo "  PR opened $br")
    fi
  done
done
for f in "${RECONCILE_TASKS_DIR:-$HOME/.claude/scheduled-tasks}"/*/SKILL.md; do
  [[ -f $f ]] || continue
  grep -qiE 'archive_session|archive' "$f" || echo "SCHEDULE-NO-ARCHIVE $(basename "$(dirname "$f")")"
done
