#!/usr/bin/env bash
# "Where are we": deterministic, in a fixed order. Not a model's interpretation.
#   bash ~/.harness/scripts/status.sh [project-dir]
# Changes nothing.
HR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
proj="${1:-}"

echo "==== HARNESS STATE ===="
sed -n '1,40p' "$HR/memory-bank/activeContext.md" 2>/dev/null || echo "  no activeContext.md"

echo
echo "==== LAST IN THE LOG ===="
grep -E '^[0-9]{4}-' "$HR/LOG.md" 2>/dev/null | tail -3 | grep . || echo "  log is empty"

[ -n "$proj" ] || { echo; echo "Pass a project folder to see its door: status.sh <project-dir>"; exit 0; }
proj="${proj%/}"

echo
echo "==== PROJECT DOOR: $proj ===="
if [ -f "$proj/NEXT.md" ]; then
  sed -n '1,60p' "$proj/NEXT.md"
else
  echo "  no NEXT.md (template: $HR/templates/NEXT.md)"
fi

echo
echo "==== PAUSE FLAG ===="
if hit=$(bash "$HR/scripts/pause-flag.sh" "$proj"); then echo "  PAUSED: $hit"; else echo "  none"; fi

if git -C "$proj" rev-parse --git-dir >/dev/null 2>&1; then
  echo
  echo "==== GIT ===="
  echo "  branch: $(git -C "$proj" rev-parse --abbrev-ref HEAD)"
  echo "  uncommitted files: $(git -C "$proj" status --porcelain | wc -l | tr -d ' ')"
  git -C "$proj" log -3 --format='  %cd · %s' --date=format:'%Y-%m-%d %H:%M' 2>/dev/null
  echo
  echo "==== PARALLEL WORK (open PRs, fresh branches) ===="
  bash "$HR/scripts/parallel-work.sh" "$proj" 2>/dev/null | sed 's/^/  /'
  echo
  echo "==== CONTEXT ===="
  (cd "$proj" && python3 "$HR/scripts/ctx-sync.py" check 2>&1 | sed 's/^/  /')
fi
exit 0
