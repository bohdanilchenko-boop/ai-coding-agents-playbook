#!/usr/bin/env python3
"""pr-bounds.py: PR files against the spec's "3. Bounds" section, and lines > 120. A throwaway git repository."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PB = Path(__file__).resolve().parents[1] / "pr-bounds.py"
SPEC = """# X
## 3. Bounds
Files: `static/app/app.js`, `tools/app_smoke.js`, directory `docs/design/x/`, `scripts/merge_pr.sh` (the call only). Lines ≤ 120.
Do not touch: `static/app/game.js`.
## 4. Rules
- `server_app.py` is mentioned here, but this is not the bounds section.
"""


def sh(d, *a):
    subprocess.run(a, cwd=d, check=True, capture_output=True)


class Bounds(unittest.TestCase):
    def repo(self, files, spec=SPEC):
        d = tempfile.mkdtemp()
        sh(d, "git", "init", "-q", "-b", "main")
        sh(d, "git", "config", "user.email", "t@t"); sh(d, "git", "config", "user.name", "t")
        Path(d, "README").write_text("x\n"); sh(d, "git", "add", "."); sh(d, "git", "commit", "-qm", "base")
        sh(d, "git", "checkout", "-qb", "pr")
        Path(d, "docs/specs").mkdir(parents=True); Path(d, "docs/specs/x.md").write_text(spec)
        for f, body in files.items():
            Path(d, f).parent.mkdir(parents=True, exist_ok=True); Path(d, f).write_text(body)
        sh(d, "git", "add", "."); sh(d, "git", "commit", "-qm", "pr")
        return d

    def run_pb(self, d):
        return subprocess.run([sys.executable, "-I", str(PB), "--repo", d, "--spec", "docs/specs/x.md", "main", "pr"],
                              capture_output=True, text=True)

    def test_inside(self):
        r = self.run_pb(self.repo({"static/app/app.js": "a\n", "docs/design/x/m.png": "p", "scripts/merge_pr.sh": "b\n"}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_outside_and_forbidden(self):
        r = self.run_pb(self.repo({"static/app/app.js": "a\n", "static/app/game.js": "g\n", "server_app.py": "m\n"}))
        self.assertEqual(r.returncode, 1)
        self.assertIn("outside §3 bounds: static/app/game.js", r.stdout)
        self.assertIn("outside §3 bounds: server_app.py", r.stdout)

    def test_forbidden_keywords_english_and_ukrainian(self):
        for word in ("Do not touch", "Forbidden", "Не чіпати", "Заборонено"):
            with self.subTest(word=word):
                r = self.run_pb(self.repo({"static/app/app.js": "a\n", "static/app/game.js": "g\n"},
                                          SPEC.replace("Do not touch", word)))
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertIn("outside §3 bounds: static/app/game.js", r.stdout)
                self.assertNotIn("static/app/app.js", r.stdout)

    def test_long_line(self):
        r = self.run_pb(self.repo({"tools/app_smoke.js": "x" * 121 + "\n" + "y" * 120 + "\n"}))
        self.assertEqual(r.returncode, 1)
        self.assertIn("line 121 > 120: tools/app_smoke.js", r.stdout)
        self.assertEqual(r.stdout.count("> 120"), 1)

    def test_edit_of_existing_long_line_is_not_new(self):
        d = self.repo({})
        Path(d, "tools/app_smoke.js").parent.mkdir(parents=True, exist_ok=True)
        sh(d, "git", "checkout", "-q", "main"); Path(d, "tools").mkdir(exist_ok=True)
        Path(d, "tools/app_smoke.js").write_text("G = [" + "'a', " * 40 + "]\n")
        sh(d, "git", "add", "."); sh(d, "git", "commit", "-qm", "long on main")
        sh(d, "git", "checkout", "-q", "pr"); sh(d, "git", "merge", "-q", "main", "-m", "m")
        Path(d, "tools/app_smoke.js").write_text("G = [" + "'a', " * 41 + "]\n")
        sh(d, "git", "commit", "-qam", "one more group")
        self.assertEqual(self.run_pb(d).returncode, 0)

    def test_routine_files_allowed(self):
        r = self.run_pb(self.repo({"static/app/app.js": "a\n", "NEXT.md": "n\n",
                                   "CHANGELOG.md": "c\n", "docs/specs/README.md": "r\n"}))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_one_removed_long_line_excuses_one_added(self):
        d = self.repo({})
        sh(d, "git", "checkout", "-q", "main"); Path(d, "tools").mkdir(exist_ok=True)
        Path(d, "tools/app_smoke.js").write_text("L" * 130 + "\n")
        sh(d, "git", "add", "."); sh(d, "git", "commit", "-qm", "long")
        sh(d, "git", "checkout", "-q", "pr"); sh(d, "git", "merge", "-q", "main", "-m", "m")
        Path(d, "tools/app_smoke.js").write_text("M" * 130 + "\n" + "N" * 130 + "\n")
        sh(d, "git", "commit", "-qam", "two long for one")
        r = self.run_pb(d)
        self.assertEqual(r.returncode, 1); self.assertEqual(r.stdout.count("> 120"), 1)

    def test_no_limit_without_rule(self):
        r = self.run_pb(self.repo({"tools/app_smoke.js": "x" * 200 + "\n"}, SPEC.replace(" Lines ≤ 120.", "")))
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
