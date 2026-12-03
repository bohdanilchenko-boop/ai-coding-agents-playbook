#!/usr/bin/env python3
"""Translate Cursor hook decisions to and from the shared harness guard."""
import json
import subprocess
import sys
from pathlib import Path


def normalize(event: dict) -> dict:
    if event["hook_event_name"] == "beforeShellExecution":
        tool = "Bash"
        arguments = {"command": event["command"]}
        if not isinstance(arguments["command"], str):
            raise ValueError("expected a shell command")
    elif event["hook_event_name"] == "preToolUse":
        tool = event["tool_name"]
        arguments = event["tool_input"]
        if not isinstance(arguments, dict):
            raise ValueError("expected tool arguments")
        tool = {"Delete": "Write", "Edit": "Write"}.get(tool, tool)
        if not any(isinstance(arguments.get(key), str) and arguments[key]
                   for key in ("file_path", "path", "target_file")):
            raise ValueError("expected a file path")
    else:
        raise ValueError("unexpected Cursor hook event")
    return {"tool_name": tool, "tool_input": arguments, "cwd": event.get("cwd")}


def main() -> None:
    try:
        event = normalize(json.load(sys.stdin))
        guard = Path(__file__).resolve().with_name("pre-tool-guard.sh")
        result = subprocess.run(
            ["bash", str(guard)], input=json.dumps(event), capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0:
            print(json.dumps({"permission": "allow"}))
            return
        message = result.stderr.strip() if result.returncode == 2 else "Harness guard failed"
    except (KeyError, TypeError, ValueError, OSError, subprocess.TimeoutExpired):
        message = "Harness guard could not validate the Cursor tool request"
    print(json.dumps({"permission": "deny", "user_message": message, "agent_message": message}))


if __name__ == "__main__":
    main()
