#!/usr/bin/env bash
# Connects this harness to the agent clients found on the machine.
#
#   git clone <this repo> ~/work/harness     # any folder; projects usually live next to it
#   bash ~/work/harness/scripts/bootstrap.sh
#
# Idempotent: safe to run again. An existing ~/.codex/AGENTS.md is moved aside to
# *.before-harness; client settings files are edited in place (only our hook entries are
# added) after a one-time backup to *.before-harness. Works on Linux and macOS (bash 3.2).
#
#   --dry-run   print what would be done, change nothing

set -uo pipefail
DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1
HR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAILED=""
fail() { FAILED="${FAILED:+$FAILED }$1"; }
run() { if [ "$DRY" -eq 1 ]; then echo "   would: $*"; else "$@"; fi; }

# link <target> <path>: symlink path -> target; an existing real file is moved aside first.
link() {
  local target="$1" path="$2"
  if [ -L "$path" ] && [ "$(readlink "$path")" = "$target" ]; then return 0; fi
  if [ -e "$path" ] || [ -L "$path" ]; then
    local bak="$path.before-harness"
    [ -e "$bak" ] || [ -L "$bak" ] && bak="$bak.$(date +%Y%m%d%H%M%S)"
    echo "   ! moving your $path -> $bak"
    run mv "$path" "$bak" || return 1
  fi
  run ln -s "$target" "$path"
}

# backup <file>: one-time copy before a settings file is edited in place.
backup() {
  [ -f "$1" ] && [ ! -e "$1.before-harness" ] && run cp -p "$1" "$1.before-harness"
  return 0
}

# link_own <target> <path>: symlink only into a free name. A file, or a link that points
# somewhere else (another skill pack, an older setup), is left alone and reported.
link_own() {
  local target="$1" path="$2"
  if [ -L "$path" ] && [ "$(readlink "$path")" = "$target" ]; then return 0; fi
  if [ -e "$path" ] || [ -L "$path" ]; then
    echo "   ! $path is already taken by something else, skipped"
    return 1
  fi
  run ln -s "$target" "$path"
}

# link_skills <dest-dir>: one symlink per skill.
link_skills() {
  local dest="$1" n=0 d name
  if [ -L "$dest" ]; then
    echo "   ! $dest is a symlink to $(readlink "$dest"): not touching it. Link skills there yourself."
    return 1
  fi
  run mkdir -p "$dest" || return 1
  for d in "$HR"/skills/*/; do
    [ -f "$d/SKILL.md" ] || continue
    name=$(basename "$d")
    link_own "${d%/}" "$dest/$name" && n=$((n + 1))
  done
  echo "   skills linked into $dest: $n"
}

echo "1. ~/.harness -> $HR"
if [ -e "$HOME/.harness" ] && [ ! -L "$HOME/.harness" ]; then
  echo "   ! ~/.harness exists and is not a symlink. Move it away and run again."
  exit 1
fi
if [ -L "$HOME/.harness" ] && [ "$(readlink "$HOME/.harness")" != "$HR" ]; then
  echo "   ! ~/.harness pointed to $(readlink "$HOME/.harness"); repointing to this clone"
fi
run ln -sfn "$HR" "$HOME/.harness" || fail home-link

echo "2. Codex"
if [ -d "$HOME/.codex" ] || command -v codex >/dev/null 2>&1; then
  run mkdir -p "$HOME/.codex"
  link "$HOME/.harness/AGENTS.md" "$HOME/.codex/AGENTS.md" || fail codex-agents
  link_skills "$HOME/.agents/skills" || fail codex-skills
  if [ "$DRY" -eq 1 ]; then
    echo "   would: install the PreToolUse guard into ~/.codex/hooks.json"
  else
    backup "$HOME/.codex/hooks.json"
    python3 "$HR/scripts/install-codex-guard.py" | sed 's/^/   /' || fail codex-guard
  fi
else
  echo "   skipped: Codex not found"
fi

echo "3. Claude Code"
if [ -d "$HOME/.claude" ] || command -v claude >/dev/null 2>&1; then
  link_skills "$HOME/.claude/skills" || fail claude-skills
  run mkdir -p "$HOME/.claude/agents"
  for f in "$HR"/agents/*.md; do
    link_own "$f" "$HOME/.claude/agents/$(basename "$f")"
  done
  if [ "$DRY" -eq 1 ]; then
    echo "   would: install hooks into ~/.claude/settings.json"
  else
    backup "$HOME/.claude/settings.json"
    python3 "$HR/scripts/install-hooks.py" || fail claude-hooks
  fi
  echo "   note: add the line  @~/.harness/AGENTS.md  to ~/.claude/CLAUDE.md"
else
  echo "   skipped: Claude Code not found"
fi

echo "4. Cursor"
if [ -d "$HOME/.cursor" ] || command -v cursor-agent >/dev/null 2>&1; then
  if [ "$DRY" -eq 1 ]; then
    echo "   would: install the guard into ~/.cursor/hooks.json"
  else
    backup "$HOME/.cursor/hooks.json"
    python3 "$HR/scripts/install-cursor-guard.py" | sed 's/^/   /' || fail cursor-guard
  fi
else
  echo "   skipped: Cursor not found"
fi

echo
if [ -n "$FAILED" ]; then
  if [ "$DRY" -eq 1 ]; then echo "Dry run: these steps would need your attention: $FAILED"; else echo "Partly installed, failed: $FAILED"; fi
  exit 1
fi
[ "$DRY" -eq 1 ] && { echo "Dry run: nothing was changed."; exit 0; }
echo "Done. Check: bash $HR/scripts/test.sh"
echo "Codex: open Settings -> Hooks (or /hooks), review and trust the new hook."
