#!/usr/bin/env python3
"""Exercise the installed Cursor callbacks with synthetic tool requests."""
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ["HARNESS_READONLY_PATHS"] = "client/raw"

root = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temp:
    config = Path(temp) / "hooks.json"
    config.write_text(json.dumps({"version": 1, "hooks": {"stop": [{"command": "true"}]}}))
    install = [sys.executable, str(root / "scripts/install-cursor-guard.py"), "--config", str(config)]
    subprocess.run(install, check=True, capture_output=True)
    first = config.read_text()
    hooks = json.loads(first)["hooks"]
    assert hooks["stop"] == [{"command": "true"}]
    subprocess.run(install, check=True, capture_output=True)
    assert config.read_text() == first
    cases = [
        ("beforeShellExecution", {"command": "cat .env.example"}, "allow"),
        ("beforeShellExecution", {"command": "cat .env"}, "deny"),
        ("preToolUse", {"tool_name": "Read", "tool_input": {"path": ".env.example"}}, "allow"),
        ("preToolUse", {"tool_name": "Read", "tool_input": {"path": ".env"}}, "deny"),
        ("preToolUse", {"tool_name": "Delete", "tool_input": {"path": "client/raw/synthetic"}}, "deny"),
        ("preToolUse", {"tool_name": "Write", "tool_input": {}}, "deny"),
    ]
    for name, args, expected in cases:
        (hook,) = hooks[name]
        assert hook["failClosed"]
        payload = {"hook_event_name": name, "cwd": temp, **args}
        output = subprocess.check_output(shlex.split(hook["command"]), input=json.dumps(payload), text=True)
        decision = json.loads(output)
        assert decision["permission"] == expected, (name, args, decision)
        if expected == "deny":
            assert decision["agent_message"] == decision["user_message"] and decision["agent_message"]
print("PASS Cursor installer, 6 shell and file payloads")
