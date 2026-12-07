#!/usr/bin/env bash
# Usage: bash merge-pr.sh <owner/repo> <N> <head-sha>
# The operator supplies comma-separated GitHub logins (no spaces):
#   MERGE_TRUSTED_REVIEWERS for independent review on every PR
#   MERGE_TRUSTED_LOCAL_CI for local CI when GitHub checks are absent or billing-blocked
# Use dedicated CI publishers. Set trust lists outside the PR checkout.
# The latest trusted verdict for the current head counts. Prefer full SHAs.
set -euo pipefail
repo=${1:?owner/repo}; n=${2:?PR number}; sha=${3:?head sha}
reviewers=${MERGE_TRUSTED_REVIEWERS:-}
ci_publishers=${MERGE_TRUSTED_LOCAL_CI:-}
[[ -n $reviewers || ${MERGE_CLAUDE_APPROVALS:-0} == 1 ]] || { echo "STOP: set MERGE_TRUSTED_REVIEWERS"; exit 1; }
# Context Sync: the project's approved requirements are up to date and acknowledged (an extra gate, loosens nothing).
# Project not in the registry — the gate does not apply; stale/unknown/behind/changed/conflict — stop.
ctx_gate="$(dirname "${BASH_SOURCE[0]}")/ctx-sync.py"
[[ -f $ctx_gate ]] || { echo "STOP: ctx-sync.py is missing — the context gate cannot be skipped"; exit 1; }
python3 "$ctx_gate" gate --repo "$repo" --point merge --agent "${CTX_AGENT:-merge-pr}" \
  || { echo "STOP: project context is not up to date / not acknowledged (ctx-sync gate)"; exit 1; }

metadata=$(gh pr view "$n" --repo "$repo" --json headRefOid,author \
  -q '[.headRefOid, .author.login] | @tsv')
IFS=$'\t' read -r head author <<<"$metadata"
[[ $head =~ ^[0-9a-f]{40}$ && -n $author ]] || { echo "STOP: invalid PR head or author"; exit 1; }
[[ $head == "$sha"* ]] || { echo "STOP: PR head $head ≠ $sha"; exit 1; }
# Verdicts are meaningful only against main or the default branch; refuse any other base.
base=$(gh pr view "$n" --repo "$repo" --json baseRefName -q .baseRefName)
default=$(gh repo view "$repo" --json defaultBranchRef -q .defaultBranchRef.name)
[[ $base == main || $base == "$default" ]] || { echo "STOP: PR base '$base' is neither main nor $default"; exit 1; }
# Tier 3: a PR labelled needs-owner merges only with OWNER_OK=<N>:<sha>,
# where <sha> (7–40 hex) is the start of exactly this head.
# The owner's "yes" is given for the commit shown: a later push or a reviewer's PASS does not replace it.
labels=$(gh pr view "$n" --repo "$repo" --json labels -q '.labels[].name')
if grep -qxE 'needs-owner' <<<"$labels"; then
  ok=${OWNER_OK:-}; ok_sha=${ok#*:}
  [[ $ok == "$n:"* && $ok_sha =~ ^[0-9a-f]{7,40}$ && $head == "$ok_sha"* ]] \
    || { echo "STOP: #$n — Tier 3 (needs-owner): the owner's \"yes\" for this head is required (OWNER_OK=$n:$head)"; exit 1; }
fi
# A change to the review rules (.claude/approvals.yml, .claude/classifiers/) always needs a human: only with OWNER_OK=<N>:<sha>.
files=$(gh pr view "$n" --repo "$repo" --json files -q '.files[].path') || { echo "STOP: cannot read the PR's files"; exit 1; }
if grep -qE '(^|/)\.claude/(approvals\.ya?ml$|classifiers/)' <<<"$files"; then
  ok=${OWNER_OK:-}; ok_sha=${ok#*:}
  [[ $ok == "$n:"* && $ok_sha =~ ^[0-9a-f]{7,40}$ && $head == "$ok_sha"* ]] \
    || { echo "STOP: #$n changes the review rules — only with the owner's \"yes\" for this head (OWNER_OK=$n:$head)"; exit 1; }
fi
comments=$(gh api "repos/$repo/issues/$n/comments" --paginate --slurp)

has_pass() {
  local kind=$1 allowed=$2 revoke=$3 candidates verdict ref resolved
  candidates=$(jq -r --arg kind "$kind" --arg allowed "$allowed" --arg revoke "$revoke" \
    --arg author "$author" --arg head "$head" '
    ($allowed | ascii_downcase | split(",")) as $trusted
    | [ .[][] | select(.user.login | type == "string" and length > 0)
        | (.user.login | ascii_downcase) as $login
        | select($login != ($author | ascii_downcase) and ($trusted | index($login)) != null)
        | . as $comment
        | (.body | split("\n")[0] | capture(
            "^" + $kind + ": (?<verdict>PASS|" + $revoke + ") head=(?<ref>[0-9a-fA-F]{7,40})(?:[ \\t\\r]|$)"
          )) as $proof
        | ($proof.ref | ascii_downcase) as $ref
        | select($head | startswith($ref))
        | {verdict: $proof.verdict, ref: $ref, updated: $comment.updated_at, id: $comment.id}
      ]
    | sort_by(.updated, .id) | reverse | .[] | [.verdict, .ref] | @tsv
  ' <<<"$comments") || return 1
  while IFS=$'\t' read -r verdict ref; do
    [[ -n $ref ]] || continue
    if [[ $ref != "$head" ]]; then
      resolved=$(gh api "repos/$repo/commits/$ref" -q .sha) || return 1
      [[ $resolved == "$head" ]] || continue
    fi
    [[ $verdict == PASS ]]
    return $?
  done <<<"$candidates"
  return 1
}

require_local_ci() {
  [[ -n $ci_publishers ]] || { echo "STOP: set MERGE_TRUSTED_LOCAL_CI"; exit 1; }
  has_pass local-ci "$ci_publishers" FAIL || { echo "STOP: no trusted local-ci PASS for $head"; exit 1; }
}

# Independent review: a trusted `review: PASS` comment, or (opt-in, MERGE_CLAUDE_APPROVALS=1) a "Claude Approvals"
# check-run from the app pinned by MERGE_CLAUDE_APP_ID (matched by id, not by name): success, on the exact head,
# completed after the head commit. Observe mode reports neutral, which does not count.
claude_ok() {
  [[ ${MERGE_CLAUDE_APPROVALS:-0} == 1 ]] || return 1
  [[ ${MERGE_CLAUDE_APP_ID:-} =~ ^[0-9]+$ ]] || { echo "STOP: set MERGE_CLAUDE_APP_ID (numeric app id)"; return 1; }
  local cr since
  cr=$(gh api "repos/$repo/commits/$head/check-runs?check_name=Claude%20Approvals&per_page=100") || return 1
  since=$(gh api "repos/$repo/commits/$head" --jq .commit.committer.date) || return 1
  jq -e --arg h "$head" --arg since "$since" --argjson app "$MERGE_CLAUDE_APP_ID" '
    [.check_runs[] | select(.name == "Claude Approvals" and .app.id == $app and .head_sha == $h
       and .status == "completed" and .conclusion == "success" and (.completed_at // "") >= $since)] | length > 0' \
    <<<"$cr" >/dev/null
}
has_pass review "$reviewers" HOLD || claude_ok || { echo "STOP: no trusted independent review PASS for $head"; exit 1; }
runs=$(gh api "repos/$repo/commits/$head/check-runs?per_page=100" -q '.check_runs[] | "\(.id)\t\(.name)\t\(.status)\t\(.conclusion)"')
echo "${runs:-<no check-runs>}"
if [[ -z $runs ]]; then
  require_local_ci
  echo "no check-runs; using local-ci: PASS head=$head"
else
  bad=$(awk -F'\t' '$3!="completed" || ($4!="success" && $4!="skipped" && $4!="neutral")' <<<"$runs")
  if [[ -n $bad ]] || ! grep -qE $'\tsuccess$' <<<"$runs"; then
    [[ -n $bad ]] || { echo "STOP: no green check-run on $head"; exit 1; }
    while IFS=$'\t' read -r id name status concl; do
      [[ -n $id ]] || continue
      [[ $status == completed ]] || { echo "STOP: $name is still $status"; exit 1; }
      ann=$(gh api "repos/$repo/check-runs/$id/annotations" -q '.[].message' 2>/dev/null || true)
      grep -qiE 'payments have failed|spending limit' <<<"$ann" \
        || { echo "STOP: $name = $concl, not a billing failure:"; echo "$ann"; exit 1; }
    done <<<"$bad"
    require_local_ci
    echo "GitHub CI is disabled by billing; using local-ci: PASS head=$head"
  fi
fi
gh pr merge "$n" --repo "$repo" --merge --match-head-commit "$head"
gh pr view "$n" --repo "$repo" --json state,mergeCommit -q '.state+" "+.mergeCommit.oid'
