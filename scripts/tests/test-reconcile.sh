#!/usr/bin/env bash
# Tests reconcile.sh: UNCOMMITTED and SCHEDULE-NO-ARCHIVE.
set -u; S="$(cd "$(dirname "$0")/.." && pwd)/reconcile.sh"; T=$(mktemp -d); ok=0; n=0
check(){ n=$((n+1)); if grep -q "$2" <<<"$1"; then ok=$((ok+1)); else echo "✗ want $2"; fi; }
nocheck(){ n=$((n+1)); if grep -q "$2" <<<"$1"; then echo "✗ unexpected $2"; else ok=$((ok+1)); fi; }
git init -q -b main "$T/r" && git -C "$T/r" commit -q --allow-empty -m init
mkdir -p "$T/tasks/a" "$T/tasks/b"; echo "run x" > "$T/tasks/a/SKILL.md"; echo "then archive_session self" > "$T/tasks/b/SKILL.md"
out=$(RECONCILE_TASKS_DIR="$T/tasks" bash "$S" "$T/r" 2>/dev/null); nocheck "$out" "UNCOMMITTED"; check "$out" "SCHEDULE-NO-ARCHIVE a"; nocheck "$out" "SCHEDULE-NO-ARCHIVE b"
echo x > "$T/r/doc.md"; mkdir -p "$T/r/node_modules"; echo y > "$T/r/node_modules/z"
out=$(RECONCILE_TASKS_DIR="$T/tasks" bash "$S" "$T/r" 2>/dev/null); check "$out" "UNCOMMITTED $T/r main files=1"
rm -rf "$T"; echo "ok $ok/$n"; [ $ok -eq $n ]
