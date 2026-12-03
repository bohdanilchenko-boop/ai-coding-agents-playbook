#!/usr/bin/env python3
"""Install the harness PreToolUse guard in Codex without replacing other hooks."""
import argparse
import json
import shlex
import tempfile
from pathlib import Path


MATCHER = "^(Bash|apply_patch)$"
SOURCE_PATH = Path("scripts/hooks/pre-tool-guard.sh")


def write_atomic(path: Path, content: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(content)
            output.close()
            temporary.chmod(mode)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def is_legacy_group(entry: dict, harness: Path) -> bool:
    if entry.get("matcher") != MATCHER or len(entry.get("hooks", [])) != 1:
        return False
    handler = entry["hooks"][0]
    command = handler.get("command", "")
    if handler != {"type": "command", "command": command, "timeout": 5}:
        return False
    try:
        arguments = shlex.split(command)
    except ValueError:
        return False
    if len(arguments) != 2 or arguments[0] != "bash":
        return False
    script = Path(arguments[1])
    if not script.is_absolute() or tuple(script.parts[-3:]) != SOURCE_PATH.parts:
        return False
    checkout = script.parents[2]
    return checkout == harness or (
        checkout.parent == harness.parent and checkout.name.startswith(f"{harness.name}-")
    )


def install(config: Path, guard: Path) -> bool:
    config = config.expanduser().resolve()
    harness = guard.parents[2]
    destination = config.parent / "hooks" / "harness-pre-tool-guard.sh"
    data = json.loads(config.read_text(encoding="utf-8")) if config.exists() else {}
    entries = data.setdefault("hooks", {}).setdefault("PreToolUse", [])
    if not isinstance(entries, list):
        raise ValueError("hooks.PreToolUse must be an array")
    command = f"HARNESS_ROOT={shlex.quote(str(harness))} bash {shlex.quote(str(destination))}"
    handler = {"type": "command", "command": command, "timeout": 5}
    group = {"matcher": MATCHER, "hooks": [handler]}

    changed = group not in entries
    if changed:
        legacy = [index for index, entry in enumerate(entries) if is_legacy_group(entry, harness)]
        if len(legacy) > 1:
            raise ValueError("multiple legacy harness hooks; keep one before reinstalling")
        if legacy:
            entries[legacy[0]] = group
        else:
            entries.append(group)

    if destination.is_symlink():
        raise ValueError(f"refusing to replace a symlink: {destination}")
    content = guard.read_bytes()
    if not destination.exists() or destination.read_bytes() != content:
        write_atomic(destination, content, 0o700)
    if changed:
        mode = config.stat().st_mode & 0o777 if config.exists() else 0o600
        write_atomic(config, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode(), mode)
    return changed


def refresh(config: Path, guard: Path) -> bool:
    """Bring an already installed copy up to date; never touch hooks.json and never install anew."""
    destination = config.expanduser().resolve().parent / "hooks" / "harness-pre-tool-guard.sh"
    if destination.is_symlink() or not destination.is_file():
        return False
    content = guard.read_bytes()
    if destination.read_bytes() == content:
        return False
    write_atomic(destination, content, 0o700)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path.home() / ".codex" / "hooks.json")
    parser.add_argument("--refresh-only", action="store_true",
                        help="update the installed guard copy if it is stale; change nothing else")
    args = parser.parse_args()
    guard = Path(__file__).resolve().parents[1] / SOURCE_PATH
    if not guard.is_file():
        parser.exit(1, f"Codex guard script missing: {guard}\n")
    if args.refresh_only:
        try:
            if refresh(args.config, guard):
                print("Codex guard copy refreshed.")
        except OSError as error:
            parser.exit(1, f"Cannot refresh the Codex guard copy: {error}\n")
        return
    try:
        changed = install(args.config, guard)
    except (OSError, ValueError, AttributeError) as error:
        parser.exit(1, f"Cannot install Codex PreToolUse: {error}\n")
    if changed:
        print("Codex PreToolUse installed. Review and trust it in Codex before use.")
    else:
        print("Codex PreToolUse already configured.")


if __name__ == "__main__":
    main()
