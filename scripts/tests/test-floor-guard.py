#!/usr/bin/env python3
"""Floor-guard test groups A and B. Real git in tempdir."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GUARD = Path(__file__).resolve().parents[1] / "floor-guard.py"
HINT = 'floor-guard: fix the code or add a commit line "floor-ok: <file> <why>"'
TEST = "def test_a():\n    assert 1 == 1\n    assert 2 == 2\n    assert 3 == 3\n"
SH = "#!/bin/sh\npython3 test_app.py\n"
RUFF = 'lint.select = ["F", "E9"]\nmax-complexity = 15\n'
OK1 = "floor-guard: ok (1 files in the diff)"
SEED = {
    "app.py": "def main():\n    return 1\n",
    "test_app.py": TEST,
    "scripts/test.sh": SH,
    "ruff.toml": RUFF,
    ".coveragerc": "[report]\nfail_under = 80\n",
    "tools/size_baseline.json": '{"max": 100}\n',
    "docs/x.md": "notes\n",
}


class FloorGuardA(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="floor-guard-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = self.tmp / "repo"
        home = self.tmp / "home"
        home.mkdir()
        self.env = os.environ.copy()
        self.env["GIT_CONFIG_NOSYSTEM"] = "1"
        self.env["HOME"] = str(home)
        self.env.pop("CI", None)
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@t")
        for rel, text in SEED.items():
            self.write(rel, text)
        self.git("add", "-A")
        self.git("commit", "-qm", "base")

    def git(self, *args: str) -> None:
        subprocess.run(
            ["git", "-C", str(self.repo), *args],
            capture_output=True, text=True, encoding="utf-8", env=self.env, check=True,
        )

    def write(self, rel: str, text: str) -> None:
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def commit(self, msg: str, body: str | None = None) -> None:
        self.git("add", "-A")
        extra = ["-m", body] if body is not None else []
        self.git("commit", "-q", "-m", msg, *extra)

    def g(self, argv=None, extra=None):
        env = self.env.copy()
        if extra:
            env.update(extra)
        if argv is None:
            argv = ["--repo", str(self.repo), "main", "HEAD"]
        return subprocess.run(
            [sys.executable, "-I", str(GUARD), *argv],
            capture_output=True, text=True, encoding="utf-8", env=env,
        )

    def step(self, files=None, rm=None, mv=None, body=None):
        self._n = getattr(self, "_n", 0) + 1
        br = "br%s" % self._n
        self.git("switch", "-q", "main")
        self.git("switch", "-q", "-c", br)
        if rm:
            self.git("rm", "-q", rm)
        if mv:
            self.git("mv", mv[0], mv[1])
        for rel, text in (files or {}).items():
            self.write(rel, text)
        self.commit("x", body)
        return self.g()

    def hit(self, files, rule: str):
        p = self.step(files=files)
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn(f"FAIL [{rule}]", p.stdout)
        return p

    def quiet(self, files):
        p = self.step(files=files)
        self.assertEqual(p.returncode, 0, p.stdout)
        return p

    def cannot(self, p) -> None:
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("could not run", p.stderr)
        self.assertNotIn("floor-guard: ok", p.stdout + p.stderr)

    def test_clean_branch(self) -> None:
        p = self.step(files={"util.py": "x = 1\n"})
        self.assertEqual((p.returncode, p.stdout.strip()), (0, OK1), p.stderr)

    def test_empty_diff(self) -> None:
        p = self.g(["--repo", str(self.repo), "main", "main"])
        self.assertEqual((p.returncode, p.stdout.strip()),
                         (0, "floor-guard: ok (0 files in the diff)"), p.stderr)

    def test_bad_ref(self) -> None:
        self.cannot(self.g(["--repo", str(self.repo), "main", "no-such-ref"]))

    def test_not_repo(self) -> None:
        empty = self.tmp / "empty"
        empty.mkdir()
        self.cannot(self.g(["--repo", str(empty), "main", "HEAD"]))

    def test_no_merge_base(self) -> None:
        self.git("switch", "-q", "--orphan", "orphan")
        self.git("commit", "-q", "--allow-empty", "-m", "orphan")
        self.cannot(self.g(["--repo", str(self.repo), "main", "orphan"]))

    def test_bad_args(self) -> None:
        self.cannot(self.g(["--repo", str(self.repo)]))
        self.cannot(self.g([]))

    def test_ci_env_same_output(self) -> None:
        self.step(files={"test_app.py": "@pytest.mark.skip\n" + TEST})
        a = self.g()
        b = self.g(extra={"CI": "true"})
        self.assertEqual((a.returncode, a.stdout), (b.returncode, b.stdout))

    def test_skip_added(self) -> None:
        p = self.step(files={"test_app.py": "@pytest.mark.skip\n" + TEST})
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertRegex(p.stdout, r"FAIL \[test-skipped\] test_app.py:\d+")
        self.assertIn(HINT, p.stdout)
        self.assertIn("floor-guard: 1 findings", p.stdout)

    def test_only_and_deselect(self) -> None:
        p = self.step(files={
            "a.test.js": 'it.only("x", () => {})\n',
            "scripts/test.sh": SH + "--deselect foo\n",
        })
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertRegex(p.stdout, r"FAIL \[test-skipped\] a\.test\.js:\d+")
        self.assertRegex(p.stdout, r"FAIL \[test-skipped\] scripts/test\.sh:\d+")

    def test_focus_call_needs_a_title(self) -> None:
        # a product helper `fit(pg)` read as a focused jasmine test (`fit(`) → 4 false FAILs
        p = self.step(files={"static/app/x.js": "function fit(pg) { return pg; }\nfit(document.body);\n"})
        self.assertNotIn("test-skipped", p.stdout)
        p = self.step(files={"a.test.js": 'fit("x", () => {})\nxit(`y`, () => {})\n'})
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertEqual(p.stdout.count("FAIL [test-skipped] a.test.js"), 2, p.stdout)

    def test_test_deleted(self) -> None:
        p = self.step(rm="test_app.py")
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("FAIL [test-deleted] test_app.py", p.stdout)
        self.assertNotIn("assert-removed", p.stdout)

    def test_test_renamed(self) -> None:
        p = self.step(mv=("test_app.py", "test_moved.py"))
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertNotIn("test-deleted", p.stdout)

    def test_assert_removed(self) -> None:
        p = self.step(files={"test_app.py": "def test_a():\n    assert 1 == 1\n"})
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("FAIL [assert-removed] test_app.py -2 +0 assertions", p.stdout)

    def test_assert_replaced(self) -> None:
        repl = "def test_a():\n    expect(1)\n    assert 2 == 2\n    assert 3 == 3\n"
        p = self.step(files={"test_app.py": repl})
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertNotIn("assert-removed", p.stdout)

    def test_unlisted(self) -> None:
        p = self.step(files={"scripts/test.sh": "#!/bin/sh\necho none\n"})
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("FAIL [test-unlisted] test_app.py", p.stdout)

    def test_unlisted_same_basename(self) -> None:
        p = self.step(files={
            "pkg/test_app.py": TEST,
            "scripts/test.sh": "#!/bin/sh\necho none\n",
        })
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("FAIL [test-unlisted] test_app.py", p.stdout)
        self.assertNotIn("pkg/test_app.py", p.stdout)
        self.assertEqual(p.stdout.count("test-unlisted"), 1)

    def test_floor_ok_covers(self) -> None:
        p = self.step(rm="test_app.py",
                      body="floor-ok: `test_app.py` moved the tests to another module")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn(
            "OK   [test-deleted] test_app.py — floor-ok: moved the tests to another module",
            p.stdout)
        self.assertNotIn("FAIL [test-deleted]", p.stdout)

    def test_floor_ok_short(self) -> None:
        p = self.step(rm="test_app.py", body="floor-ok: test_app.py ok")
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("floor-ok without a reason: test_app.py", p.stdout)
        self.assertIn("FAIL [test-deleted] test_app.py", p.stdout)

    def test_floor_ok_other_file(self) -> None:
        p = self.step(rm="test_app.py", body="floor-ok: app.py moved the tests to another module")
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("FAIL [test-deleted] test_app.py", p.stdout)
        self.assertNotIn("OK   [test-deleted]", p.stdout)

    def test_docs_mention_silent(self) -> None:
        p = self.step(files={"docs/x.md": "# noqa\n@pytest.mark.skip\npytest.mark.skip\n"})
        self.assertEqual((p.returncode, p.stdout.strip()), (0, OK1), p.stdout)

    def test_silencers(self) -> None:
        cases = (
            ("a.py", "x = 1  # type: ignore\n"),
            ("a.js", "x = 1 // eslint-disable-next-line\n"),
            ("b.js", "x = 1 /* istanbul ignore next */\n"),
            ("c.py", "x = 1  # pragma: no cover\n"),
        )
        for rel, text in cases:
            with self.subTest(rel=rel):
                p = self.step(files={rel: text})
                self.assertEqual(p.returncode, 1, p.stdout)
                self.assertIn("FAIL [silencer]", p.stdout)

    def test_silencer_in_string(self) -> None:
        p = self.quiet({"app.py": 'HINT = "eslint-disable does not count"\n'})
        self.assertEqual(p.stdout.strip(), OK1)

    def test_noqa_allowlist_tests(self) -> None:
        self.quiet({"test_app.py": TEST + "import x  # noqa: E402\n"})

    def test_noqa_bare_in_tests(self) -> None:
        self.hit({"test_app.py": TEST + "# noqa\n"}, "silencer")

    def test_noqa_product(self) -> None:
        p = self.hit({"app.py": "x = 1  # noqa: BLE001\n"}, "silencer")
        self.assertIn("app.py", p.stdout)

    def test_stub_nie(self) -> None:
        self.hit({"app.py": "def f():\n    raise NotImplementedError\n"}, "stub")

    def test_broad_except_pass(self) -> None:
        forms = (
            "try:\n    x()\nexcept:\n    pass\n",
            "try:\n    x()\nexcept Exception as e: pass\n",
        )
        for body in forms:
            with self.subTest(body=body):
                p = self.step(files={"app.py": body})
                self.assertEqual(p.returncode, 1, p.stdout)
                self.assertIn("FAIL [stub]", p.stdout)

    def test_narrow_except_pass(self) -> None:
        self.quiet({"app.py": "try:\n    x()\nexcept ValueError:\n    pass\n"})

    def test_js_empty_catch(self) -> None:
        self.hit({"a.js": "try { x() } catch (e) {}\n"}, "stub")

    def test_threshold_loosened(self) -> None:
        self.hit({"ruff.toml": 'lint.select = ["F", "E9"]\nmax-complexity = 20\n'},
                 "threshold-loosened")

    def test_threshold_tightened(self) -> None:
        self.quiet({"ruff.toml": 'lint.select = ["F", "E9"]\nmax-complexity = 12\n'})

    def test_coverage_min_lowered(self) -> None:
        self.hit({".coveragerc": "[report]\nfail_under = 70\n"},
                 "threshold-loosened")

    def test_coverage_min_raised(self) -> None:
        self.quiet({".coveragerc": "[report]\nfail_under = 90\n"})

    def test_threshold_removed(self) -> None:
        self.hit({".coveragerc": "[report]\n"}, "threshold-removed")

    def test_no_direction_key(self) -> None:
        self.quiet({"ruff.toml": RUFF + 'target-version = "py313"\n'})

    def test_select_narrowed(self) -> None:
        self.hit({"ruff.toml": 'lint.select = ["F"]\nmax-complexity = 15\n'},
                 "rule-unselected")

    def test_select_widened(self) -> None:
        self.quiet({"ruff.toml": 'lint.select = ["F", "E9", "E701"]\nmax-complexity = 15\n'})

    def test_eslint_off(self) -> None:
        self.hit({"eslint.config.js": 'export default [{ rules: { x: "off" } }]\n'},
                 "rule-off")

    def test_baseline_ignored(self) -> None:
        p = self.quiet({"tools/size_baseline.json": '{"max": 120}\n'})
        self.assertEqual(p.stdout.strip(), OK1)


if __name__ == "__main__":
    unittest.main()
