#!/usr/bin/env bash
# Tests finish-task.sh against a temp bare remote with a stubbed gh.
set -uo pipefail
script="$(cd "$(dirname "$0")/.." && pwd)/finish-task.sh"
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
fail=0; ok() { echo "ok - $1"; }; ko() { echo "FAIL - $1"; fail=1; }

mkdir -p "$t/bin"
cat > "$t/bin/gh" <<EOF
#!/usr/bin/env bash
state="$t/pr"
case "\$1 \$2" in
  "pr view") [ -f "\$state" ] && { echo https://example.test/pr/1; exit 0; }; exit 1;;
  "pr create") echo create >> "$t/creates"; touch "\$state";;
esac
EOF
chmod +x "$t/bin/gh"; export PATH="$t/bin:$PATH"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

git init -q --bare "$t/remote.git"
git clone -q "$t/remote.git" "$t/w" 2>/dev/null
cd "$t/w"; git config user.email t@t; git config user.name t
git checkout -q -b main; echo a > a; git add a; git commit -qm init; git push -q origin main

# 1. refuses on main
echo b > b
if "$script" "$t/w" "x" >/dev/null 2>&1; then ko "refuse on main"; else ok "refuse on main"; fi

# 2. dirty branch: commits, pushes, creates PR, URL last line
git checkout -q -b feat
echo 'ignored' > .gitignore; echo s > ignored
out=$("$script" "$t/w" "feat: b") && [ "$(echo "$out" | tail -1)" = https://example.test/pr/1 ] && ok "url last line" || ko "url last line ($out)"
[ "$(git log -1 --format=%s)" = "feat: b" ] && ok "committed" || ko "committed"
git ls-files --error-unmatch ignored >/dev/null 2>&1 && ko "gitignore respected" || ok "gitignore respected"
[ "$(git --git-dir="$t/remote.git" rev-parse feat)" = "$(git rev-parse HEAD)" ] && ok "pushed" || ko "pushed"

# 3. second run: clean tree, PR exists -> no new PR
"$script" "$t/w" "again" >/dev/null && [ "$(wc -l < "$t/creates" | tr -d ' ')" = 1 ] && ok "no duplicate PR" || ko "no duplicate PR"

# 4. push failure -> non-zero
git remote set-url origin "$t/missing.git"; echo c > c
if "$script" "$t/w" "c" >/dev/null 2>&1; then ko "push failure exits non-zero"; else ok "push failure exits non-zero"; fi

exit $fail
