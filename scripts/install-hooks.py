#!/usr/bin/env python3
"""Installs the harness hooks into ~/.claude/settings.json, keeping the rest of the settings.

A separate file rather than a heredoc inside bootstrap.sh — so that nested quotes and
non-ASCII text do not depend on which shell and which bash version the machine has.
"""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--settings", type=Path, default=Path.home() / ".claude/settings.json")
path = parser.parse_args().settings.expanduser()
try:
    settings = json.loads(path.read_text(encoding="utf-8"))
except FileNotFoundError:
    settings = {}

hooks = settings.setdefault("hooks", {})
template = Path(__file__).resolve().parents[1] / "claude-config/settings.json"
(guard_group,) = json.loads(template.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
(guard_handler,) = guard_group["hooks"]
pre_tool = hooks.setdefault("PreToolUse", [])
# The guard is found by its command, not by matcher: when the tool list in the template grows, the existing group is updated in place instead of adding a second one with the same command.
ours = [group for group in pre_tool
        if any(handler.get("command") == guard_handler["command"] for handler in group.get("hooks", []))]
if not ours:
    pre_tool.append(guard_group)
    guard_state = "added"
elif all(group.get("matcher") == guard_group["matcher"] for group in ours):
    guard_state = "already present"
else:
    for group in ours:
        group["matcher"] = guard_group["matcher"]
    guard_state = "updated"


def add(event, msg, timeout):
    """The session-start hook is found by the script name: a repeated run updates it in place."""
    cmd = 'python3 "$HOME/.harness/scripts/ctx-sync.py" check --all --hook'
    for group in hooks.setdefault(event, []):
        for h in group.get("hooks", []):
            if "ctx-sync.py" in h.get("command", ""):
                h.update(command=cmd, timeout=timeout, statusMessage=msg)
                return "updated"
    hooks[event].append({"hooks": [{"type": "command", "command": cmd,
                                    "timeout": timeout, "statusMessage": msg}]})
    return "added"

a = add("SessionStart", "Checking context…", 30)

path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("   ✓ Claude hooks: PreToolUse %s, SessionStart %s" % (guard_state, a))
