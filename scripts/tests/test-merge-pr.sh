#!/usr/bin/env bash
# Merge gate regression tests. Every GitHub call uses a local stub.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
MERGE=$ROOT/scripts/merge-pr.sh
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
SHA=0123456789abcdef0123456789abcdef01234567
mkdir -p "$T/bin" "$T/fx"
export FIXTURE=$T/fx HOME=$T/home
mkdir -p "$HOME"

cat >"$T/bin/gh" <<'EOF'
#!/usr/bin/env python3
import json, os, sys
fx = os.environ["FIXTURE"]
args = sys.argv[1:]
def read(name):
    p = os.path.join(fx, name)
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
open(os.path.join(fx, "gh.log"), "a", encoding="utf-8").write(" ".join(args) + "\n")
if args[:2] == ["pr", "merge"]:
    assert args[args.index("--match-head-commit") + 1] == read("head")
    open(os.path.join(fx, "merged"), "a", encoding="utf-8").write("merge\n")
    sys.exit(0)
if args[:2] == ["pr", "view"]:
    js = args[args.index("--json") + 1]
    q = args[args.index("-q") + 1]
    if js == "headRefOid,author":
        sys.stdout.write(read("head") + "\t" + read("author") + "\n")
    elif js == "labels":
        if read("labels-unavailable"):
            sys.stderr.write("fixture: GitHub labels unavailable\n")
            sys.exit(44)
        sys.stdout.write(read("labels"))
    elif js == "files":
        sys.stdout.write(read("files"))
    elif js == "baseRefName":
        sys.stdout.write((read("base") or "main") + "\n")
    elif "mergeCommit" in js:
        sys.stdout.write("MERGED deadbeef\n")
    else:
        sys.stderr.write("stub: unknown view " + q + "\n")
        sys.exit(2)
    sys.exit(0)
if args[:2] == ["repo", "view"]:
    sys.stdout.write((read("default") or "main") + "\n")
    sys.exit(0)
if args[:1] == ["api"]:
    url = args[1]
    if "/issues/" in url and url.endswith("/comments"):
        if read("comments-unavailable"):
            sys.stderr.write("fixture: GitHub comments unavailable\n")
            sys.exit(43)
        assert "--paginate" in args and "--slurp" in args
        authors = {"review:": "reviewer", "local-ci:": "ci-runner"}
        comments = [
            {"id": i, "body": body,
             "user": {"login": read(f"comment-author-{i}") or authors[body.split()[0]]},
             "updated_at": "2026-11-15T12:00:00Z"}
            for i, body in enumerate(read("bodies").splitlines(), start=1)
        ]
        print(json.dumps([comments[:1], comments[1:]]))
    elif "check_name=" in url:
        sys.stdout.write(read("claude_runs") or '{"check_runs":[]}')
    elif "/commits/" in url and "--jq" in args:
        sys.stdout.write((read("head_date") or "2026-12-01T00:00:00Z") + "\n")
    elif "/commits/" in url and not url.endswith("check-runs?per_page=100"):
        if read("resolved-head"):
            sys.stdout.write(read("resolved-head"))
        else:
            sys.stdout.write(read("head"))
    elif read("api-unavailable"):
        sys.stderr.write("fixture: GitHub check-runs unavailable\n")
        sys.exit(42)
    elif "/annotations" in url:
        sys.stdout.write(read("ann"))
    else:
        sys.stdout.write(read("runs"))
    sys.exit(0)
sys.stderr.write("stub: unknown command\n")
sys.exit(2)
EOF
chmod +x "$T/bin/gh"
export PATH="$T/bin:$PATH"
export MERGE_TRUSTED_REVIEWERS=reviewer MERGE_TRUSTED_LOCAL_CI=ci-runner

ok=0
run() {
  local name=$1 want=$2 needle=$3 merge=$4
  rm -f "$FIXTURE/merged" "$FIXTURE/gh.log"
  set +e
  out=$(bash "$MERGE" acme/site 7 "$SHA" 2>&1)
  rc=$?
  set -e
  merged=no
  [[ -f $FIXTURE/merged ]] && merged=yes
  if [[ $rc == "$want" && $merged == "$merge" && $out == *"$needle"* ]]; then
    echo "ok $name"
    ok=$((ok + 1))
  else
    echo "FAIL $name rc=$rc want=$want merged=$merged"
    printf '%s\n' "$out"
    exit 1
  fi
}

put() {
  printf '%s' "$2" >"$FIXTURE/$1"
}

# 1. zero check-runs and a local PASS
put head "$SHA"
put author "builder"
put bodies "review: PASS head=$SHA
local-ci: PASS head=$SHA
"
put runs ""
run "zero+local-ci" 0 "using local-ci" yes

# 2. zero check-runs without a local PASS
put bodies "review: PASS head=$SHA
"
run "zero-without" 1 "trusted local-ci" no

# 3. a red check that is not a billing failure
put runs $'11\tci\tcompleted\tfailure\n'
put ann "tests failed"
run "real-fail" 1 "not a billing failure" no

# 3b. this route has no exception for documentation — without an independent review a PR does not merge, whatever it changes
put runs $'11\tci\tcompleted\tsuccess\n'
put bodies "local-ci: PASS head=$SHA
"
run "docs-or-not-review-is-required" 1 "trusted independent review" no
put bodies "review: PASS head=$SHA
"

# 4. PR author submits the review
put author "Reviewer"
put runs $'11\tci\tcompleted\tsuccess\n'
run "self-review-with-green-ci" 1 "trusted independent review" no

# 5. billing failure and a local PASS
put author "builder"
put bodies "review: PASS head=$SHA
local-ci: PASS head=$SHA
"
put runs $'11\tci\tcompleted\tfailure\n'
put ann "recent payments have failed"
run "billing+local-ci" 0 "disabled by billing" yes

# 6. a 7-character short sha in review: PASS
put bodies "review: PASS head=${SHA:0:7}
"
put runs $'11\tci\tcompleted\tsuccess\n'
run "short-sha-pass" 0 "MERGED" yes

# 7. a foreign or too-short sha does not pass
put bodies "review: PASS head=deadbee
"
run "wrong-short-sha" 1 "trusted independent review" no

# The caller's head must still be the PR head.
put bodies "review: PASS head=$SHA"
put head "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
run "pr-head-changed" 1 "PR head aaaa" no
put head "$SHA"

put comment-author-1 "outside"
run "untrusted-review" 1 "trusted independent review" no
put comment-author-1 "REVIEWER"
run "case-insensitive-login" 0 "MERGED" yes
put comment-author-1 ""

put bodies "review: PASS head=${SHA:0:7}"
put resolved-head "${SHA:0:7}000000000000000000000000000000000"
run "short-sha-resolves-to-different-commit" 1 "trusted independent review" no
put resolved-head ""

put bodies "review: PASS head=$SHA
review: HOLD head=$SHA"
run "latest-review-hold" 1 "trusted independent review" no
put comment-author-2 "outside"
run "untrusted-hold-cannot-revoke-review" 0 "MERGED" yes
put comment-author-2 ""

put bodies "review: PASS head=$SHA
local-ci: PASS head=$SHA"
put runs ""
put comment-author-2 "outside"
run "untrusted-local-ci-without-check-runs" 1 "trusted local-ci" no
put comment-author-2 ""
put author "ci-runner"
run "pr-author-cannot-attest-local-ci" 1 "trusted local-ci" no
put author "builder"
put comment-author-2 "outside"
put runs $'11\tci\tcompleted\tfailure\n'
run "untrusted-local-ci-with-billing-failure" 1 "trusted local-ci" no
put comment-author-2 ""
put runs ""
put bodies "review: PASS head=$SHA
local-ci: PASS head=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
run "stale-local-ci" 1 "trusted local-ci" no
put bodies "review: PASS head=$SHA
local-ci: PASS head=$SHA
local-ci: FAIL head=$SHA"
run "latest-local-ci-fail" 1 "trusted local-ci" no

put bodies "review: PASS head=$SHA
local-ci: PASS head=$SHA"
put comments-unavailable yes
run "comment-api-outage-stops-merge" 43 "fixture: GitHub comments unavailable" no
put comments-unavailable ""
put api-unavailable yes
run "api-outage-stops-merge" 42 "fixture: GitHub check-runs unavailable" no
put api-unavailable ""
run "retry-after-api-recovery" 0 "MERGED" yes

MERGE_TRUSTED_REVIEWERS='' run "missing-review-trust" 1 "MERGE_TRUSTED_REVIEWERS" no
MERGE_TRUSTED_LOCAL_CI='' run "missing-local-ci-trust" 1 "MERGE_TRUSTED_LOCAL_CI" no
put runs $'11\tci\tcompleted\tsuccess\n'
MERGE_TRUSTED_LOCAL_CI='' run "green-github-ci-needs-no-local-ci-config" 0 "MERGED" yes
# Merge only into main or the default branch (local-ci never computes PASS elsewhere).
put base weak
run "base-not-main-or-default" 1 "neither main" no
put base release; put default release
run "default-branch-base-merges" 0 "MERGED" yes
put base ""; put default ""
# Tier 3 on the common route — the needs-owner label requires a "yes" for this head.
put labels $'docs\nneeds-owner\n'
run "m3-label-without-ok" 1 "Tier 3" no
OWNER_OK=7 run "m3-bare-number-is-not-ok" 1 "Tier 3" no
OWNER_OK=8:$SHA run "m3-ok-for-another-pr" 1 "Tier 3" no
OWNER_OK=7:fedcba9876543210 run "m3-ok-for-another-head" 1 "Tier 3" no
OWNER_OK=7: run "m3-empty-sha" 1 "Tier 3" no
OWNER_OK=7:${SHA:0:7} run "m3-ok-short-sha-merges" 0 "MERGED" yes
OWNER_OK=7:$SHA run "m3-ok-full-sha-merges" 0 "MERGED" yes
put labels $'needs-owner-later\n'
run "m3-similar-label-not-gated" 0 "MERGED" yes
put labels ""; put labels-unavailable yes
run "m3-labels-api-outage-stops-merge" 44 "labels unavailable" no
put labels-unavailable ""
# Guard on the Claude Approvals policy files and the app check-run.
put files $'src/a.ts\n.claude/approvals.yml\n'
run "policy-change-needs-owner" 1 "review rules" no
OWNER_OK=7:$SHA run "policy-change-with-ok-merges" 0 "MERGED" yes
put files $'x/.claude/classifiers/c/def.yml\n'
run "classifier-change-needs-owner" 1 "review rules" no
put files $'src/a.ts\n'
cr() { printf '{"check_runs":[{"name":"Claude Approvals","app":{"id":%s},"head_sha":"%s","status":"completed","conclusion":"%s","completed_at":"%s"}]}' "$@"; }
export MERGE_CLAUDE_APPROVALS=1 MERGE_CLAUDE_APP_ID=999
put bodies ""
put claude_runs "$(cr 999 $SHA success 2026-12-02T00:00:00Z)"
run "claude-check-success-merges" 0 "MERGED" yes
put claude_runs "$(cr 111 $SHA success 2026-12-02T00:00:00Z)"
run "claude-check-foreign-app" 1 "trusted independent review" no
put claude_runs "$(cr 999 fedcba9876543210fedcba9876543210fedcba98 success 2026-12-02T00:00:00Z)"
run "claude-check-other-head" 1 "trusted independent review" no
put claude_runs "$(cr 999 $SHA neutral 2026-12-02T00:00:00Z)"
run "claude-check-observe-neutral" 1 "trusted independent review" no
put claude_runs "$(cr 999 $SHA success 2026-11-30T00:00:00Z)"
run "claude-check-stale-before-commit" 1 "trusted independent review" no
put claude_runs "$(cr 999 $SHA success 2026-12-02T00:00:00Z)"
MERGE_CLAUDE_APP_ID='' run "claude-check-needs-pinned-app-id" 1 "MERGE_CLAUDE_APP_ID" no
unset MERGE_CLAUDE_APPROVALS MERGE_CLAUDE_APP_ID
run "claude-check-off-by-default" 1 "trusted independent review" no
echo "$ok/46 ok"
[[ $ok == 46 ]]
