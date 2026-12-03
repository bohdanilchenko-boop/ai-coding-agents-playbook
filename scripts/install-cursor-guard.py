#!/usr/bin/env python3
"""Configure Cursor to call the harness guard without replacing other hooks."""
import argparse
import json
import shlex
import tempfile
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path.home() / ".cursor/hooks.json")
    args = parser.parse_args()
    path = args.config.expanduser().resolve()
    script = Path(__file__).resolve().with_name("hooks") / "cursor-pre-tool-guard.py"
    try:
        config = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"version": 1}
        if config.get("version") != 1:
            raise ValueError("expected Cursor hooks version 1")
        hooks = config.setdefault("hooks", {})
        handler = {"command": f"python3 {shlex.quote(str(script))}", "timeout": 8, "failClosed": True}
        additions = {
            "beforeShellExecution": handler,
            "preToolUse": {**handler, "matcher": "^(Read|Write|Edit|Delete)$"},
        }
        changed = False
        for event, definition in additions.items():
            entries = hooks.setdefault(event, [])
            if definition not in entries:
                entries.append(definition)
                changed = True
        if changed:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
                temporary = Path(output.name)
                try:
                    json.dump(config, output, ensure_ascii=False, indent=2)
                    output.write("\n")
                    output.close()
                    if path.exists():
                        temporary.chmod(path.stat().st_mode & 0o777)
                    temporary.replace(path)
                finally:
                    temporary.unlink(missing_ok=True)
    except (OSError, ValueError, AttributeError) as error:
        parser.exit(1, f"Cannot install Cursor guard: {error}\n")
    print("Cursor harness guard installed." if changed else "Cursor harness guard already configured.")


if __name__ == "__main__":
    main()
