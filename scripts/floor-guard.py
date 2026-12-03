#!/usr/bin/env python3
"""floor-guard: a PR diff must not go green by the cheapest route.

Set of moves: addyosmani/agent-skills, MIT License, Copyright (c) 2025 Addy Osmani
"""
from __future__ import annotations

import re
import subprocess
import sys

HINT = 'floor-guard: fix the code or add a commit line "floor-ok: <file> <why>"'
OK_RE = re.compile(r"^floor-ok:\s+(?:`([^`]+)`|(\S+))\s*(.*)$")
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
SKIP_RE = re.compile(
    r"@pytest\.mark\.(skip|skipif|xfail)\b|pytest\.(skip|xfail)\("
    r"|unittest\.skip|\.skipTest\("
    r"|\b(it|test|describe)\.(skip|only|todo)\("
    r"""|\bx(it|describe|test)\(\s*["'`]|\bf(it|describe)\(\s*["'`]"""  # a title first, not `fit(pg)`
    r"|--deselect|--ignore[= ]"
    r'''|-k\s+["']?not\b'''
)
ASSERT_RE = re.compile(
    r"\bassert\w*\b|self\.(assert|fail)|pytest\.(raises|fail)\b|\bexpect\(|\.should\b"
)
SILENCER_RE = re.compile(
    r"#\s*(noqa|type:\s*ignore|pragma:\s*no\s*cover|nosec|pylint:\s*disable)"
    r"|(//|/\*)\s*(eslint-disable|@ts-(ignore|nocheck|expect-error)"
    r"|(istanbul|c8) ignore)"
)
NOQA_RE = re.compile(r"#\s*noqa(?:\s*:\s*([A-Z0-9,\s]*))?")
NIE_RE = re.compile(r"\braise\s+NotImplementedError\b")
BROAD_RE = re.compile(
    r"^\s*except(?:\s+(Exception|BaseException))?(?:\s+as\s+\w+)?\s*:\s*(.*)$"
)
CATCH_RE = re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}")
KEY_RE = re.compile(r"""([\w.-]+)["']?\s*[:=]\s*(\d+(?:\.\d+)?)""")
SELECT_CODE_RE = re.compile(r"""['"]([A-Z][A-Z0-9]*)['"]""")
OFF_RE = re.compile(r"""['"]off['"]""")
LINE_EXT = (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sh")
JS_TEST = tuple("." + k + e for k in ("test", "spec") for e in (".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"))
CONFIG_EXACT = (
    "ruff.toml", "pyproject.toml", "setup.cfg", ".coveragerc", "pytest.ini",
    "tox.ini", "eslint.config.js", "eslint.config.mjs", "eslint.config.cjs",
)
MAXS = ("max", "limit", "complexity", "budget")
MINS = ("fail_under", "fail-under", "min", "threshold", "branches", "lines", "functions", "statements")


def die(reason: str) -> None:
    print("floor-guard: could not run: " + reason, file=sys.stderr)
    sys.exit(2)


def parse_cli(argv: list[str]) -> tuple[str, str, str]:
    repo = "."
    rest: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--repo":
            if i + 1 >= len(argv):
                die("no DIR after --repo")
            repo = argv[i + 1]
            i += 2
            continue
        if a.startswith("-"):
            die("unknown flag " + a)
        rest.append(a)
        i += 1
    if len(rest) != 2:
        die("<base> <head> are required")
    return repo, rest[0], rest[1]


def git(repo: str, *args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["git", "-C", repo, "-c", "core.quotePath=false", *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
    except OSError as exc:
        die(str(exc))
        raise


def is_test_file(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    wrapped = "/" + path + "/"
    if "/tests/" in wrapped or "/__tests__/" in wrapped:
        return True
    if name.startswith("test_") and name.endswith(".py"):
        return True
    return name.endswith("_test.py") or name.endswith(JS_TEST)


def line_file(path: str) -> bool:
    if path.endswith((".yml", ".yaml")):
        return path.startswith(".github/workflows/")
    return path.endswith(LINE_EXT)


def is_listing(path: str) -> bool:
    return path == "scripts/test.sh" or (
        path.startswith(".github/workflows/") and path.endswith(".yml")
    )


def file_name(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def is_config(name: str) -> bool:
    if name.endswith("_baseline.json"):
        return True
    if name in CONFIG_EXACT:
        return True
    return name.startswith(("jest.config.", "vitest.config.", ".nycrc"))


def allowed_noqa(text: str) -> bool:
    found = NOQA_RE.search(text)
    if found is None:
        return False
    raw = found.group(1)
    if raw is None:
        return False
    codes = []
    for part in raw.split(","):
        code = part.strip()
        if code:
            codes.append(code)
    if not codes:
        return False
    allowed = ("E402", "F401", "F811")
    return all(code in allowed for code in codes)


def key_dir(key: str) -> str:
    lower = key.lower()
    for token in MAXS:
        if token in lower:
            return "max"
    for token in MINS:
        if token in lower:
            return "min"
    return ""


def threshold_items(rows: list) -> list:
    items = []
    for ln, text in rows:
        for found in KEY_RE.finditer(text):
            direction = key_dir(found.group(1))
            if not direction:
                continue
            item = (found.group(1), float(found.group(2)), direction, ln)
            items.append(item)
    return items


def select_codes(rows: list) -> set:
    codes = set()
    for _, text in rows:
        if "select" in text:
            codes.update(SELECT_CODE_RE.findall(text))
    return codes


def parse_diff(text: str) -> list[dict]:
    files: list[dict] = []
    cur = None
    old_ln = new_ln = 0
    for line in text.splitlines():
        if line.startswith("diff --git "):
            if cur is not None:
                files.append(cur)
            rest = line[len("diff --git "):]
            mid = rest.find(" b/")
            old = rest[2:mid] if rest.startswith("a/") and mid >= 0 else ""
            new = rest[mid + 3:] if mid >= 0 else ""
            if len(old) >= 2 and old[0] == '"':
                old = old[1:-1]
            if len(new) >= 2 and new[0] == '"':
                new = new[1:-1]
            cur = {
                "old": old, "new": new, "deleted": False, "renamed": False,
                "added": [], "removed": [],
            }
            continue
        if cur is None:
            continue
        if line.startswith("deleted file mode"):
            cur["deleted"] = True
        elif line.startswith("rename from "):
            cur["renamed"] = True
            cur["old"] = line[len("rename from "):]
        elif line.startswith("rename to "):
            cur["renamed"] = True
            cur["new"] = line[len("rename to "):]
        elif line.startswith("@@ "):
            m = HUNK_RE.match(line)
            if m:
                old_ln = int(m.group(1))
                new_ln = int(m.group(3))
        elif line.startswith("+") and not line.startswith("+++"):
            cur["added"].append((new_ln, line[1:]))
            new_ln += 1
        elif line.startswith("-") and not line.startswith("---"):
            cur["removed"].append((old_ln, line[1:]))
            old_ln += 1
        elif line.startswith(" "):
            old_ln += 1
            new_ln += 1
    if cur is not None:
        files.append(cur)
    return files


def parse_floor_ok(log: str) -> tuple[dict[str, str], list[str]]:
    covered: dict[str, str] = {}
    short: list[str] = []
    seen: set[str] = set()
    for raw in log.splitlines():
        m = OK_RE.match(raw.strip())
        if not m:
            continue
        path = m.group(1) or m.group(2)
        reason = m.group(3).strip()
        if len(reason) >= 10:
            covered[path] = reason
        elif path not in seen:
            seen.add(path)
            short.append(path)
    return covered, short


def main() -> int:
    repo, base, head = parse_cli(sys.argv[1:])
    p = git(repo, "rev-parse", "--is-inside-work-tree")
    if p.returncode != 0 or p.stdout.strip() != "true":
        die("not a git repo")
    for ref in (base, head):
        p = git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options",
                ref + "^{commit}")
        if p.returncode != 0:
            die("unknown ref " + ref)
    p = git(repo, "merge-base", base, head)
    if p.returncode != 0 or not p.stdout.strip():
        die("no merge-base")
    mb = p.stdout.strip()
    p = git(repo, "diff", "-M", "--unified=0", "--no-color", "--no-ext-diff", mb, head)
    if p.returncode != 0:
        die("git diff")
    files = parse_diff(p.stdout)
    p = git(repo, "log", "--format=%B", mb + ".." + head)
    if p.returncode != 0:
        die("git log")
    covered, shorts = parse_floor_ok(p.stdout)
    p = git(repo, "ls-tree", "-r", "--name-only", "--full-tree", head)
    if p.returncode != 0:
        die("git ls-tree")
    at_head = set(p.stdout.splitlines())
    findings: list[tuple[str, str, int, str]] = []
    list_rm: list[str] = []
    list_add: list[str] = []
    for f in files:
        path = f["old"] if f["deleted"] else f["new"]
        name = file_name(path)
        if name.endswith("_baseline.json"):
            continue
        if f["deleted"] and not f["renamed"] and is_test_file(f["old"]):
            findings.append(("test-deleted", f["old"], 0, ""))
        added = f["added"]
        if line_file(path):
            for i, (ln, text) in enumerate(added):
                if SKIP_RE.search(text):
                    findings.append(("test-skipped", path, ln, text))
                if SILENCER_RE.search(text):
                    if not (is_test_file(path) and allowed_noqa(text)):
                        findings.append(("silencer", path, ln, text))
                if not is_test_file(path) and NIE_RE.search(text):
                    findings.append(("stub", path, ln, text))
                bm = BROAD_RE.match(text)
                rest = None
                if bm is not None:
                    rest = bm.group(2).split("#")[0].strip()
                nxt = ""
                if i + 1 < len(added):
                    nxt = added[i + 1][1]
                nxt_body = nxt.split("#")[0].strip()
                if rest == "pass" or (rest == "" and nxt_body == "pass"):
                    findings.append(("stub", path, ln, text))
                if CATCH_RE.search(text):
                    findings.append(("stub", path, ln, text))
        if is_test_file(path) and path in at_head:
            n_rm = sum(len(ASSERT_RE.findall(t)) for _, t in f["removed"])
            n_add = sum(len(ASSERT_RE.findall(t)) for _, t in added)
            if n_rm > n_add:
                msg = f"-{n_rm} +{n_add} assertions"
                findings.append(("assert-removed", path, 0, msg))
        if is_listing(path):
            list_rm.extend(t for _, t in f["removed"])
            list_add.extend(t for _, t in added)
        if is_config(name):
            removed_keys = threshold_items(f["removed"])
            added_keys = threshold_items(added)
            by_key: dict = {}
            seen_n: dict = {}
            for item in added_keys:
                by_key.setdefault(item[0], []).append(item)
            for key, val, direction, ln in removed_keys:
                idx = seen_n.get(key, 0)
                seen_n[key] = idx + 1
                paired = by_key.get(key, [])
                if idx >= len(paired):
                    findings.append(("threshold-removed", path, ln, key))
                    continue
                new_val = paired[idx][1]
                if direction == "min" and new_val < val:
                    findings.append(("threshold-loosened", path, ln, key))
                elif direction == "max" and new_val > val:
                    findings.append(("threshold-loosened", path, ln, key))
        if name in ("ruff.toml", "pyproject.toml"):
            old_c = select_codes(f["removed"])
            new_c = select_codes(added)
            for code in sorted(old_c - new_c):
                findings.append(("rule-unselected", path, 0, code))
        if name in ("eslint.config.js", "eslint.config.mjs", "eslint.config.cjs"):
            for ln, text in added:
                if OFF_RE.search(text):
                    findings.append(("rule-off", path, ln, text))
    if list_rm:
        for path in sorted(at_head):
            if not is_test_file(path):
                continue
            rx = re.compile(r"(^|[^A-Za-z0-9_./-])" + re.escape(path) + r"(?![A-Za-z0-9_./-])")
            if any(rx.search(x) for x in list_rm) and not any(rx.search(x) for x in list_add):
                findings.append(("test-unlisted", path, 0, ""))
    k = 0
    for rule, path, line, text in findings:
        if path in covered:
            print(f"OK   [{rule}] {path} — floor-ok: {covered[path]}")
            continue
        loc = path if line == 0 else f"{path}:{line}"
        extra = (" " + text[:120]) if text else ""
        print(f"FAIL [{rule}] {loc}{extra}")
        k += 1
    for path in shorts:
        if path not in covered:
            print("floor-ok without a reason: " + path)
    if k == 0:
        print(f"floor-guard: ok ({len(files)} files in the diff)")
        return 0
    print(f"floor-guard: {k} findings")
    print(HINT)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
