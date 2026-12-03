#!/usr/bin/env python3
"""Check bootstrap upgrades an existing Claude settings file without duplicates."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
installer = root / "scripts/install-hooks.py"
template = json.loads((root / "claude-config/settings.json").read_text())
custom = {"matcher": "Custom", "hooks": [{"type": "command", "command": "true"}]}
with tempfile.TemporaryDirectory() as directory:
    settings = Path(directory) / "settings.json"
    settings.write_text(json.dumps({"hooks": {"PreToolUse": [custom]}, "permissions": {"deny": []}}))
    command = [sys.executable, str(installer), "--settings", str(settings)]
    subprocess.run(command, check=True, capture_output=True)
    first = settings.read_text()
    data = json.loads(first)
    assert data["permissions"] == {"deny": []}
    assert data["hooks"]["PreToolUse"] == [custom, *template["hooks"]["PreToolUse"]]
    for event in ("SessionStart",):
        assert data["hooks"][event] == template["hooks"][event]
    subprocess.run(command, check=True, capture_output=True)
    assert settings.read_text() == first
    settings.write_text("{invalid")
    result = subprocess.run(command, capture_output=True)
    assert result.returncode != 0 and settings.read_text() == "{invalid"
    # an old guard group with a narrower matcher is updated in place — no second group with the same command
    (guard,) = template["hooks"]["PreToolUse"]
    old = {"matcher": "Read|Edit|Write|MultiEdit|Bash", "hooks": guard["hooks"]}
    settings.write_text(json.dumps({"hooks": {"PreToolUse": [custom, old]}}))
    subprocess.run(command, check=True, capture_output=True)
    upgraded = json.loads(settings.read_text())["hooks"]["PreToolUse"]
    assert upgraded == [custom, guard], upgraded
    once = settings.read_text()
    subprocess.run(command, check=True, capture_output=True)
    assert settings.read_text() == once
    # the template matcher covers every tool the guard has a branch for (View and apply_patch are not Claude tools)
    import re
    source = (root / "scripts/hooks/pre-tool-guard.sh").read_text()
    handled = set(re.findall(r'"(\w+)"', re.search(r"if tool in \(([^)]*)\):", source).group(1))) | {"Bash"}
    missing = sorted(tool for tool in handled - {"View"} if not re.fullmatch(guard["matcher"], tool))
    assert not missing, f"guard handles {missing}, matcher {guard['matcher']} never sends them"
print("PASS existing Claude config, repeated install, malformed input, matcher upgrade, matcher covers the guard")
