#!/usr/bin/env bash
# Deterministic PreToolUse guard for Claude Code and Codex:
# blocks reading/passing secret files, modifying read-only folders (config/readonly-paths.txt)
# and pushing directly to main.
# Exit 2 blocks the tool call in both clients.
set -euo pipefail

exec python3 -c '
import json
import os
import re
import shlex
import subprocess
import sys

GUARD_PATH = os.path.realpath(os.path.abspath(sys.argv[1]))
HARNESS_ROOT = os.path.realpath(
    os.environ.get("HARNESS_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(GUARD_PATH)))
)


def block(msg: str) -> None:
    sys.stderr.write(f"BLOCKED by pre-tool-guard: {msg}\n")
    sys.exit(2)


try:
    payload = json.load(sys.stdin)
except Exception:
    block("invalid hook JSON payload")

if not isinstance(payload, dict):
    block("hook payload must be a JSON object")

tool = payload.get("tool_name", "")
inp = payload.get("tool_input")
if inp is None:
    inp = {}
if not isinstance(inp, dict):
    block("tool_input must be a JSON object")

SECRET_PATH_RX = re.compile(
    r"((?:^|[\s\"\x27=/])(?:\.credentials\.json|\.ssh/id_[a-z0-9_]+)(?=[\"\x27 \t\r\n]|$)|"
    r"\.config/harness/[A-Za-z0-9_.-]+\.key|"
    r"(?:^|[\s\"\x27=/])(?:\.cursor-api-key|\.config/gh/hosts\.yml|\.codex/auth\.json)(?=[\"\x27 \t\r\n]|$)|"
    r"(?:^|[\s\"\x27=/])[^\s\"\x27/]+\.(?:secret|pem)(?=[\"\x27 \t\r\n]|$))",
    re.I,
)
ENV_TOKEN_RX = re.compile(
    r"(?:^|[\s\"\x27=:(\[<])((?:[^\s\"\x27;&|<>()\[\]]*/)?([^\s\"\x27/;&|<>()\[\]]*\.env(?:\.[A-Za-z0-9_.-]+)?))(?=$|[\s\"\x27;&|<>),\]])",
    re.I,
)
SAFE_ENV_BASES = {"process.env", "meta.env", "import.meta.env", "window.env", "global.env"}
SAFE_ENV_SUFFIXES = (".example", ".sample", ".template", ".dist")

def readonly_rx():
    """Read-only folders: one path fragment per line in config/readonly-paths.txt, plus HARNESS_READONLY_PATHS (a:b)."""
    items = [x for x in os.environ.get("HARNESS_READONLY_PATHS", "").split(":") if x.strip()]
    try:
        with open(os.path.join(HARNESS_ROOT, "config", "readonly-paths.txt"), encoding="utf-8") as fh:
            items += [ln.strip() for ln in fh if ln.strip() and not ln.lstrip().startswith("#")]
    except OSError:
        pass
    items = [re.escape(x.strip().strip("/")) for x in items if x.strip().strip("/")]
    if not items:
        return None
    return re.compile(r"(?:^|[\s\"\x27=/])(?:" + "|".join(items) + r")(?:/|$)", re.I)


RAW_PATH_RX = readonly_rx()
RAW_MUTATE_RX = re.compile(
    r"(?:\b(?:rm|mv|cp|ln|unlink|rmdir|mkdir|touch|install|dd|tee|chmod|chown|truncate|rsync)\b|"
    r"\bsed\s+-i|\bperl\s+-[^\s]*[pi]|\bgit\s+(?:rm|mv|checkout|restore|clean|apply)\b|"
    r">>?|\.(?:write_text|write_bytes|unlink|rmdir|rename|replace|mkdir|touch)\b|"
    r"\bos\.(?:remove|unlink|rmdir|rename|replace|makedirs|mkdir)\b|"
    r"\bshutil\.(?:move|copy|copy2|rmtree)\b|"
    r"\bopen\s*\([^)]*[\"\x27][wax+])",
    re.I,
)


def has_secret_ref(s: str) -> bool:
    if not s:
        return False
    if SECRET_PATH_RX.search(s):
        return True
    for m in ENV_TOKEN_RX.finditer(s):
        base = m.group(2).lower()
        if base in SAFE_ENV_BASES or any(base.startswith(f"{p}.") for p in SAFE_ENV_BASES):
            continue
        if base.endswith(SAFE_ENV_SUFFIXES):
            continue
        if base == ".env" or base.startswith(".env.") or base.endswith(".env"):
            return True
    return False


def git_out(repo_dir: str, *args: str) -> tuple[int, str]:
    try:
        res = subprocess.run(
            ["git", "-C", repo_dir, *args],
            capture_output=True,
            text=True,
            timeout=2,
        )
        return res.returncode, res.stdout.strip()
    except Exception:
        return 1, ""


def split_tokens(seg: str) -> list[str]:
    try:
        return shlex.split(seg, comments=False)
    except ValueError:
        return seg.split()


def check_git_push(cmd: str, start_dir: str) -> None:
    cur_dir = os.path.expanduser(start_dir or os.getcwd())
    for seg in re.split(r"\s*(?:&&|\|\||;|\n)\s*", cmd):
        seg = seg.strip()
        if not seg:
            continue
        tokens = split_tokens(seg)
        if not tokens:
            continue
        if tokens[0] == "cd" and len(tokens) >= 2 and not tokens[1].startswith("-"):
            cur_dir = os.path.normpath(os.path.join(cur_dir, os.path.expanduser(tokens[1])))
            continue
        for idx, tok in enumerate(tokens):
            if os.path.basename(tok) != "git":
                continue
            repo_dir = cur_dir
            i = idx + 1
            subcmd = None
            while i < len(tokens):
                t = tokens[i]
                if t == "-C" and i + 1 < len(tokens):
                    repo_dir = os.path.normpath(os.path.join(repo_dir, os.path.expanduser(tokens[i + 1])))
                    i += 2
                    continue
                if t.startswith("-C") and len(t) > 2:
                    repo_dir = os.path.normpath(os.path.join(repo_dir, os.path.expanduser(t[2:])))
                    i += 1
                    continue
                if t in ("-c", "--git-dir", "--work-tree", "--namespace") and i + 1 < len(tokens):
                    i += 2
                    continue
                if t.startswith("-"):
                    i += 1
                    continue
                subcmd = t
                break
            if subcmd != "push":
                continue
            args = tokens[i + 1 :]
            if any(
                a in ("--force", "--force-with-lease", "--force-if-includes")
                or a.startswith("--force-with-lease=")
                or (a.startswith("-") and not a.startswith("--") and "f" in a[1:])
                for a in args
            ):
                block("force-push is forbidden without explicit user run in terminal")

            rc, top = git_out(repo_dir, "rev-parse", "--show-toplevel")
            is_harness = rc == 0 and os.path.realpath(top) == HARNESS_ROOT
            if is_harness:
                continue

            if any(a in ("--all", "--mirror") for a in args):
                block("git push --all/--mirror is blocked on project repos")

            pos: list[str] = []
            j = 0
            opts_with_val = {"--repo", "--receive-pack", "--exec", "-o", "--push-option"}
            while j < len(args):
                a = args[j]
                if a == "--":
                    pos.extend(args[j + 1 :])
                    break
                if a in opts_with_val:
                    j += 2
                    continue
                if a.startswith("-"):
                    j += 1
                    continue
                pos.append(a)
                j += 1

            refspecs = pos[1:] if len(pos) > 1 else []
            rc_br, head_br = git_out(repo_dir, "rev-parse", "--abbrev-ref", "HEAD")
            current_branch = head_br if rc_br == 0 else ""

            if not refspecs:
                if current_branch in ("main", "master", "HEAD", ""):
                    block("direct push from main/master/unknown branch on project repos is blocked; open a PR branch instead")
            else:
                for raw_ref in refspecs:
                    ref = raw_ref.lstrip("+")
                    dst = ref.split(":", 1)[1] if ":" in ref else ref
                    dst = dst.removeprefix("refs/heads/")
                    if dst in ("main", "master") or (dst == "HEAD" and current_branch in ("main", "master", "HEAD", "")):
                        block("direct push to main or master on project repos is blocked; open a PR branch instead")


file_path = str(inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or inp.get("target_file") or "")
cmd = str(inp.get("command") or "")

def check_path(path: str, *, edit: bool) -> None:
    if has_secret_ref(path):
        block(f"reading or editing secret path is forbidden without explicit user run in terminal ({path})")
    if edit and RAW_PATH_RX and RAW_PATH_RX.search(path):
        block(f"read-only folder, see config/readonly-paths.txt ({path})")


if tool in ("Read", "View", "Edit", "Write", "MultiEdit", "NotebookEdit", "Grep", "Glob"):
    check_path(file_path, edit=tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"))
elif tool == "apply_patch":
    for path in re.findall(r"^\*\*\* (?:(?:Add|Delete|Update) File|Move to): (.+)$", cmd, re.M):
        check_path(path.strip(), edit=True)
elif tool == "Bash":
    if has_secret_ref(cmd):
        block("command references protected secret/key file; run key commands in user terminal with explicit approval")
    if RAW_PATH_RX and RAW_PATH_RX.search(cmd) and RAW_MUTATE_RX.search(cmd):
        block("mutating a read-only folder via shell is forbidden (config/readonly-paths.txt)")
    if re.search(r"\bgit\b.*\bpush\b", cmd):
        check_git_push(cmd, str(payload.get("cwd") or ""))

sys.exit(0)
' "$0"
