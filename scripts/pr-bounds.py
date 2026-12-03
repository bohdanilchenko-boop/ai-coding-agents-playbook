#!/usr/bin/env python3
"""pr-bounds: a PR diff stays inside the bounds named in the spec.

Checks the PR diff against the spec: every changed file must be named in section "## 3." (a path in `…`; a directory
with a trailing `/` covers everything under it), and when the section says "≤ 120", no added .js/.py/.css/.sh line
is longer than 120 characters. Text after "Do not touch" / "Forbidden" (or the Ukrainian "Не чіпати" / "Заборонено")
in section 3 grants no permission.

Usage: pr-bounds.py --repo <dir> --spec <docs/specs/x.md> <base> <head>
Exit 0 — in bounds; 1 — violations found (one per line); 2 — launch error.
"""
import re
import subprocess
import sys

PATHISH = re.compile(r"^[A-Za-z0-9_.\-/]+(\.[A-Za-z0-9]+|/)$")
CODE = (".js", ".py", ".css", ".sh", ".mjs")
# routine files that every step may touch and that no §3 lists (edit to fit your repos)
ROUTINE = ("NEXT.md", "CHANGELOG.md", "docs/specs/README.md")


def git(repo, *a):
    p = subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"pr-bounds: git {' '.join(a[:2])}: {p.stderr.strip()[:200]}")
    return p.stdout


def bounds(spec_text):
    sec = re.split(r"(?m)^## 3\.", spec_text, maxsplit=1)
    if len(sec) < 2:
        sys.exit('pr-bounds: the spec has no "## 3." section')
    body = re.split(r"(?m)^## 4\.", sec[1], maxsplit=1)[0]
    limit = "≤ 120" in body or "<= 120" in body
    body = re.split(r"Не чіпати|Заборонено|Do not touch|Forbidden", body)[0]
    allowed = set()
    for tok in re.findall(r"`([^`]+)`", body):
        tok = re.sub(r"(:\d+[\-–\d]*|\s*~\s*\d+.*)$", "", tok.strip())
        if PATHISH.match(tok) and ("/" in tok or "." in tok):
            allowed.add(tok)
    return allowed, limit


def covered(path, allowed):
    return path in allowed or any(a.endswith("/") and path.startswith(a) for a in allowed) or \
        any(path == r or r.endswith("/") and path.startswith(r) for r in ROUTINE)


def main(argv):
    try:
        i = argv.index("--repo"); repo = argv[i + 1]; del argv[i:i + 2]
        i = argv.index("--spec"); spec = argv[i + 1]; del argv[i:i + 2]
        base, head = argv
    except (ValueError, IndexError):
        print(__doc__)
        return 2
    text = git(repo, "show", f"{head}:{spec}")
    allowed, limit = bounds(text)
    allowed.add(spec)
    mb = git(repo, "merge-base", base, head).strip()
    files = [f for f in git(repo, "diff", "--name-only", mb, head).split("\n") if f]
    bad = [f"outside §3 bounds: {f}" for f in files if not covered(f, allowed)]
    if limit:
        cur, olds = None, 0  # olds: lines > 120 removed in the hunk; each excuses one added line (an edit of an existing long line)
        for line in git(repo, "diff", "-U0", "--no-color", mb, head).split("\n"):
            if line.startswith("+++ "):
                cur = line[6:] if line.startswith("+++ b/") else None
            elif line.startswith("@@"):
                olds = 0
            elif line.startswith("-") and not line.startswith("---") and len(line) - 1 > 120:
                olds += 1
            elif cur and cur.endswith(CODE) and line.startswith("+") and len(line) - 1 > 120:
                if olds:
                    olds -= 1
                else:
                    bad.append(f"line {len(line) - 1} > 120: {cur}: {line[1:61]}…")
    for b in bad:
        print("!! " + b)
    print(f"pr-bounds: files {len(files)} · in bounds {len(files) - sum(b.startswith('outside') for b in bad)} · "
          f"violations {len(bad)}" + (" · lines ≤ 120" if limit else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
