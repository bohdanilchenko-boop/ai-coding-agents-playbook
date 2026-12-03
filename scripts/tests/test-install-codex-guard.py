#!/usr/bin/env python3
"""Exercise the installed Codex matcher and guard with synthetic tool events."""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["HARNESS_READONLY_PATHS"] = "client/raw"

INSTALLER = Path(__file__).resolve().parents[1] / "install-codex-guard.py"


class CodexGuardTest(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name).resolve()
        self.config = self.root / ".codex" / "hooks.json"

    def install_guard(self):
        return subprocess.run(
            [sys.executable, str(INSTALLER), "--config", str(self.config)],
            capture_output=True, text=True, cwd=self.root,
        )

    def test_preserves_existing_hooks_and_is_idempotent(self):
        sync = [{"hooks": [{"type": "command", "command": "echo fixture"}]}]
        custom = [{"matcher": "^Other$", "hooks": [{"type": "command", "command": "true"}]}]
        original = {"description": "fixture", "hooks": {"SessionStart": sync, "PreToolUse": custom}}
        self.config.parent.mkdir()
        self.config.write_text(json.dumps(original), encoding="utf-8")
        first = self.install_guard()
        self.assertEqual(first.returncode, 0, first.stderr)
        installed = self.config.read_bytes()
        data = json.loads(installed)
        self.assertEqual(data["description"], original["description"])
        self.assertEqual(data["hooks"]["SessionStart"], sync)
        self.assertEqual(data["hooks"]["PreToolUse"][:-1], custom)
        second = self.install_guard()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.config.read_bytes(), installed)

    def test_refresh_only_updates_a_stale_copy_and_nothing_else(self):
        self.assertEqual(self.install_guard().returncode, 0)
        installed = self.config.parent / "hooks" / "harness-pre-tool-guard.sh"
        config_before = self.config.read_bytes()
        current = installed.read_bytes()
        installed.write_bytes(b"#!/usr/bin/env bash\n# stale copy from an older checkout\nexit 0\n")
        refresh = [sys.executable, str(INSTALLER), "--config", str(self.config), "--refresh-only"]
        first = subprocess.run(refresh, capture_output=True, text=True, cwd=self.root)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("refreshed", first.stdout)
        self.assertEqual(installed.read_bytes(), current)
        self.assertEqual(self.config.read_bytes(), config_before)
        second = subprocess.run(refresh, capture_output=True, text=True, cwd=self.root)
        self.assertEqual((second.returncode, second.stdout), (0, ""))

    def test_refresh_only_does_not_install_where_nothing_was_installed(self):
        self.config.parent.mkdir(parents=True)
        self.config.write_text('{"hooks": {}}', encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(INSTALLER), "--config", str(self.config), "--refresh-only"],
            capture_output=True, text=True, cwd=self.root,
        )
        self.assertEqual((result.returncode, result.stdout), (0, ""))
        self.assertFalse((self.config.parent / "hooks").exists())
        self.assertEqual(self.config.read_text(encoding="utf-8"), '{"hooks": {}}')

    def test_invalid_configuration_is_preserved(self):
        self.config.parent.mkdir()
        self.config.write_text("{invalid", encoding="utf-8")
        result = self.install_guard()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.config.read_text(encoding="utf-8"), "{invalid")

    def test_moves_legacy_guard_without_reordering_other_hooks(self):
        source = INSTALLER.parent / "hooks" / "pre-tool-guard.sh"
        existing = {"matcher": "^Other$", "hooks": [{"type": "command", "command": "true"}]}
        legacy = {"matcher": "^(Bash|apply_patch)$", "hooks": [
            {"type": "command", "command": f"bash {shlex.quote(str(source))}", "timeout": 5}
        ]}
        self.config.parent.mkdir()
        self.config.write_text(json.dumps({"hooks": {"PreToolUse": [legacy, existing]}}))
        result = self.install_guard()
        self.assertEqual(result.returncode, 0, result.stderr)
        entries = json.loads(self.config.read_text())["hooks"]["PreToolUse"]
        self.assertEqual(len(entries), 2)
        self.assertIn("harness-pre-tool-guard.sh", entries[0]["hooks"][0]["command"])
        self.assertEqual(entries[1], existing)

    def test_installed_hook_handles_codex_shell_and_patch_payloads(self):
        installation = self.install_guard()
        self.assertEqual(installation.returncode, 0, installation.stderr)
        (group,) = json.loads(self.config.read_text())["hooks"]["PreToolUse"]
        (handler,) = group["hooks"]
        installed = self.config.parent / "hooks" / "harness-pre-tool-guard.sh"
        assignment, shell, target = shlex.split(handler["command"])
        self.assertEqual(shell, "bash")
        self.assertEqual(Path(target), installed)
        self.assertEqual(installed.read_bytes(), INSTALLER.with_name("hooks").joinpath("pre-tool-guard.sh").read_bytes())
        name, value = assignment.split("=", 1)
        self.assertEqual(name, "HARNESS_ROOT")
        cases = [
            ("Bash", "cat .env.example", 0),
            ("Bash", "cat .env", 2),
            ("apply_patch", "*** Begin Patch\n*** Add File: .env.example\n+x\n*** End Patch", 0),
            ("apply_patch", "*** Begin Patch\n*** Update File: .env\n*** End Patch", 2),
            ("apply_patch", "*** Begin Patch\n*** Delete File: client/raw/fixture\n*** End Patch", 2),
            ("apply_patch", "*** Begin Patch\n*** Update File: fixture\n*** Move to: .env\n*** End Patch", 2),
        ]
        for tool, command, expected in cases:
            with self.subTest(tool=tool, command=command):
                self.assertIsNotNone(re.search(group["matcher"], tool))
                event = {
                    "hook_event_name": "PreToolUse",
                    "tool_name": tool,
                    "tool_input": {"command": command},
                    "cwd": str(self.root),
                }
                result = subprocess.run(
                    [shell, target], input=json.dumps(event), env=dict(os.environ, **{name: value}),
                    capture_output=True, text=True, cwd=self.root,
                )
                self.assertEqual(result.returncode, expected, result.stderr)
                if expected == 2:
                    self.assertIn("BLOCKED by pre-tool-guard", result.stderr)


if __name__ == "__main__":
    unittest.main()
