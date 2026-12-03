#!/usr/bin/env bash
# Project pause flag — one source of truth for all scripts and agents (AGENTS.md, "Projects and doors").
# Door: the first existing one of NEXT.md, memory-bank/activeContext.md, README.md, CLAUDE.md. The flag is looked for
# only in the first `**Focus:**` line: the door's header grows, and the word "stop" somewhere in it is not a pause yet.
# Flag words: whole-word capital PAUSE / PAUSED / STOP / BLOCKED, ON HOLD, and the Ukrainian ПАУЗА / СТОП / заморожен.
# Exit 0 and a line "<door>\t<Focus line>" — paused; 1 — not paused; 2 — no door.
#   bash scripts/pause-flag.sh <repo-dir>
r=${1%/}
for f in NEXT.md memory-bank/activeContext.md README.md CLAUDE.md; do
  [ -f "$r/$f" ] || continue
  hit=$(grep -m1 -F '**Focus:**' "$r/$f" | grep -E 'ПАУЗА|СТОП|\bBLOCKED\b|ON HOLD|заморожен|\bPAUSED?\b|\bSTOP\b')
  [ -n "$hit" ] || exit 1
  printf '%s\t%s\n' "$f" "$hit"; exit 0
done
exit 2
