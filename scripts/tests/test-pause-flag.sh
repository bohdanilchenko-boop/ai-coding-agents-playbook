#!/usr/bin/env bash
# Pause flag — only the first **Focus:** line in the project door (scripts/pause-flag.sh).
set -uo pipefail
H=$(cd "$(dirname "$0")/../.." && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; fail=0
ok(){ if [ "$2" = "$3" ]; then echo "ok  $1"; else echo "✗ $1: expected '$3', got '$2'"; fail=1; fi; }
PF="$H/scripts/pause-flag.sh"
mkdir -p "$T/work/deep" "$T/work/top" "$T/work/none" "$T/work/nodoor"
{ for i in $(seq 1 14); do echo "line $i"; done; echo '**Focus:** PAUSED. The owner said: wait.'; } > "$T/work/deep/NEXT.md"
printf '%s\n' '# Door' 'Do not touch the sheets. STOP list of prices in the table.' '**Focus:** copy comes next.' > "$T/work/top/NEXT.md"
printf '%s\n' '# Door' '**Focus:** working.' '**Focus:** PAUSED long ago, second Focus line.' > "$T/work/none/NEXT.md"
bash "$PF" "$T/work/deep" >/dev/null; ok "Focus on line 15 with PAUSED — paused" "$?" "0"
bash "$PF" "$T/work/top" >/dev/null; ok "STOP in the header, not in Focus — not paused" "$?" "1"
bash "$PF" "$T/work/none" >/dev/null; ok "only the first Focus line counts" "$?" "1"
bash "$PF" "$T/work/nodoor" >/dev/null; ok "no door — 2" "$?" "2"
# flag words: English whole-word capitals and the Ukrainian equivalents
focus(){ mkdir -p "$T/work/kw"; printf '%s\n' '# Door' "**Focus:** $1" > "$T/work/kw/NEXT.md"; bash "$PF" "$T/work/kw" >/dev/null; echo $?; }
ok "PAUSED — paused" "$(focus 'PAUSED until the contract is signed.')" "0"
ok "PAUSE — paused" "$(focus 'PAUSE, waiting for the owner.')" "0"
ok "STOP — paused" "$(focus 'STOP. Do not start anything.')" "0"
ok "BLOCKED — paused" "$(focus 'BLOCKED by the vendor.')" "0"
ok "ON HOLD — paused" "$(focus 'ON HOLD.')" "0"
ok "lowercase stop in a sentence — not paused" "$(focus 'do not stop until the tests pass; paused work resumed.')" "1"
ok "STOP inside a longer word — not paused" "$(focus 'UNSTOPPABLE progress, PAUSELESS.')" "1"
ok "Ukrainian ПАУЗА — paused" "$(focus 'ПАУЗА. Чекаємо.')" "0"
ok "Ukrainian СТОП — paused" "$(focus 'СТОП до рішення.')" "0"
ok "Ukrainian заморожен — paused" "$(focus 'проєкт заморожено.')" "0"
ok "no head -10 left anywhere for the pause check" "$(grep -lE 'head -10.*(ПАУЗА|BLOCKED)' "$H"/scripts/*.sh "$H"/scripts/*.py 2>/dev/null | wc -l | tr -d ' ')" "0"
[ "$fail" -eq 0 ] && echo "pause-flag: ok"; exit "$fail"
