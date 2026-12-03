#!/usr/bin/env bash
# Negative-path and allowlist tests for pre-tool-guard.sh.
set -uo pipefail

HR="$(cd "$(dirname "$0")/../.." && pwd)"
GUARD="$HR/scripts/hooks/pre-tool-guard.sh"
T="$(mktemp -d)"
export HARNESS_READONLY_PATHS=client/raw   # test read-only directory
trap 'rm -rf "$T"' EXIT

ok=0
fail=0

run_guard() {
  local name="$1" want="$2" payload="$3" want_msg="${4:-}"
  local rc=0 out=""
  out=$(HARNESS_ROOT="$HR" bash "$GUARD" 2>&1 <<<"$payload") || rc=$?
  if [ "$rc" -ne "$want" ]; then
    echo "✗ $name: expected rc=$want got rc=$rc ($out)"
    fail=$((fail + 1))
    return
  fi
  if [ -n "$want_msg" ] && [[ "$out" != *"$want_msg"* ]]; then
    echo "✗ $name: expected msg '$want_msg' got '$out'"
    fail=$((fail + 1))
    return
  fi
  ok=$((ok + 1))
}

mkdir -p "$T/proj"
git -C "$T/proj" init -q -b main
git -C "$T/proj" config user.email t@t.local
git -C "$T/proj" config user.name t
touch "$T/proj/a.txt"
git -C "$T/proj" add a.txt
git -C "$T/proj" commit -q -m init

# 1. Fail closed on malformed or non-dict JSON
run_guard "invalid-json" 2 '{bad json' "invalid hook JSON"
run_guard "array-json" 2 '[]' "must be a JSON object"

# 2. Secret file & .env guards (allow templates and JS process.env)
run_guard "read-dotenv" 2 '{"tool_name":"Read","tool_input":{"file_path":"/tmp/.env"}}' "secret path"
run_guard "read-dotenv-local" 2 '{"tool_name":"Read","tool_input":{"file_path":"app/.env.local"}}' "secret path"
run_guard "read-named-dotenv" 2 '{"tool_name":"Read","tool_input":{"file_path":"/home/u/work/.staging.env"}}' "secret path"
run_guard "bash-cat-dotenv" 2 '{"tool_name":"Bash","tool_input":{"command":"cat .env.production"}}' "protected secret"
# a broad permission to read the home directory must not open files with keys
run_guard "read-cursor-key" 2 '{"tool_name":"Read","tool_input":{"file_path":"/home/u/.cursor-api-key"}}' "secret path"
run_guard "bash-cat-gh-hosts" 2 '{"tool_name":"Bash","tool_input":{"command":"cat ~/.config/gh/hosts.yml"}}' "protected secret"
run_guard "read-codex-auth" 2 '{"tool_name":"Read","tool_input":{"file_path":"/home/u/.codex/auth.json"}}' "secret path"
run_guard "read-harness-key" 2 '{"tool_name":"Read","tool_input":{"file_path":"/home/u/.config/harness/api.key"}}' "secret path"
run_guard "bash-cat-harness-key" 2 '{"tool_name":"Bash","tool_input":{"command":"cat ~/.config/harness/api.key"}}' "protected secret"
run_guard "read-codex-hooks-ok" 0 '{"tool_name":"Read","tool_input":{"file_path":"/home/u/.codex/hooks.json"}}'
run_guard "bash-gh-config-dir-ok" 0 '{"tool_name":"Bash","tool_input":{"command":"ls ~/.config/gh"}}'
# NotebookEdit, Grep, Glob — the same rules as for Read/Edit
run_guard "grep-dotenv" 2 '{"tool_name":"Grep","tool_input":{"pattern":"KEY","path":"/tmp/app/.env"}}' "secret path"
run_guard "grep-dir-ok" 0 '{"tool_name":"Grep","tool_input":{"pattern":"KEY","path":"/tmp/app/src"}}'
run_guard "glob-dir-ok" 0 '{"tool_name":"Glob","tool_input":{"pattern":"**/*.md","path":"/tmp/app"}}'
run_guard "notebook-edit-raw" 2 '{"tool_name":"NotebookEdit","tool_input":{"notebook_path":"/home/u/work/client/raw/a.ipynb","new_source":"x"}}' "read-only"
run_guard "notebook-edit-ok" 0 '{"tool_name":"NotebookEdit","tool_input":{"notebook_path":"/tmp/app/a.ipynb","new_source":"x"}}'
run_guard "read-dotenv-example-ok" 0 '{"tool_name":"Read","tool_input":{"file_path":"/tmp/.env.example"}}'
run_guard "read-dotenv-sample-ok" 0 '{"tool_name":"Read","tool_input":{"file_path":"/tmp/.env.sample"}}'
run_guard "bash-js-process-env-ok" 0 '{"tool_name":"Bash","tool_input":{"command":"node -e \"console.log(process.env.NODE_ENV)\""}}'
run_guard "bash-dotenv-py-ok" 0 '{"tool_name":"Bash","tool_input":{"command":"python3 dotenv.py"}}'

# 3. read-only folder: read vs mutation
run_guard "raw-read-ok" 0 '{"tool_name":"Read","tool_input":{"file_path":"/home/u/work/client/raw/file.pdf"}}'
run_guard "raw-bash-ls-ok" 0 '{"tool_name":"Bash","tool_input":{"command":"ls -la client/raw/"}}'
run_guard "raw-bash-python-rm" 2 '{"tool_name":"Bash","tool_input":{"command":"python3 -c \"import os; os.remove(\u0027client/raw/x\u0027)\""}}' "read-only"
run_guard "raw-bash-unlink" 2 '{"tool_name":"Bash","tool_input":{"command":"unlink client/raw/x"}}' "read-only"

# 4. git push bypass & branch protections
run_guard "push-harness-spoof-proj" 2 "{\"tool_name\":\"Bash\",\"cwd\":\"$T/proj\",\"tool_input\":{\"command\":\"echo harness && git push origin main\"}}" "direct push"
run_guard "push-bare-on-main" 2 "{\"tool_name\":\"Bash\",\"cwd\":\"$T/proj\",\"tool_input\":{\"command\":\"git push\"}}" "direct push"
run_guard "push-force-with-lease" 2 "{\"tool_name\":\"Bash\",\"cwd\":\"$T/proj\",\"tool_input\":{\"command\":\"git push --force-with-lease origin feat/x\"}}" "force-push"
run_guard "push-cd-to-proj" 2 "{\"tool_name\":\"Bash\",\"cwd\":\"$HR\",\"tool_input\":{\"command\":\"cd $T/proj && git push upstream HEAD:main\"}}" "direct push"
run_guard "push-dash-c-to-proj" 2 "{\"tool_name\":\"Bash\",\"cwd\":\"$HR\",\"tool_input\":{\"command\":\"git -C $T/proj push origin main\"}}" "direct push"
run_guard "push-harness-ok" 0 "{\"tool_name\":\"Bash\",\"cwd\":\"$HR\",\"tool_input\":{\"command\":\"git push origin main\"}}"
run_guard "push-harness-force-blocked" 2 "{\"tool_name\":\"Bash\",\"cwd\":\"$HR\",\"tool_input\":{\"command\":\"git push --force origin main\"}}" "force-push"

git -C "$T/proj" checkout -q -b feat/test
run_guard "push-proj-feature-ok" 0 "{\"tool_name\":\"Bash\",\"cwd\":\"$T/proj\",\"tool_input\":{\"command\":\"git push -u origin feat/test\"}}"
run_guard "push-proj-bare-feature-ok" 0 "{\"tool_name\":\"Bash\",\"cwd\":\"$T/proj\",\"tool_input\":{\"command\":\"git push\"}}"


# 5. with no read-only directories configured the rule stays silent
unset HARNESS_READONLY_PATHS
rc=0; HARNESS_ROOT="$T" bash "$GUARD" >/dev/null 2>&1 <<<'{"tool_name":"Bash","tool_input":{"command":"unlink client/raw/x"}}' || rc=$?
[ "$rc" -eq 0 ] && echo "ok  no readonly config → allowed" || { echo "✗ no readonly config: rc=$rc"; exit 1; }

echo "$ok/$((ok + fail)) ok"
[ "$fail" -eq 0 ]
