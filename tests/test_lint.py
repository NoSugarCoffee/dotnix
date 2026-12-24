"""Tests for scripts/lint.sh, with stub linters and a fake `nix`."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "lint.sh"

LINTERS = ["statix", "deadnix", "nixfmt", "ruff", "shellcheck"]

# Records its arguments, then runs what follows --command.
FAKE_NIX = """#!/usr/bin/env bash
echo "$*" >> "$STUB_DIR/nix.log"
while [ "$1" != --command ]; do shift; done
shift
exec "$@"
"""

# Records its name and arguments; fails if its name is in $FAILING.
FAKE_LINTER = """#!/usr/bin/env bash
name=${0##*/}
echo "$name $*" >> "$STUB_DIR/linters.log"
echo "ruff cache off: ${RUFF_NO_CACHE:-}" >> "$STUB_DIR/env.log"
case " $FAILING " in *" $name "*) exit 3 ;; esac
"""


class LintTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "repo"
        self.stubs = Path(tmp.name) / "stubs"
        self.stubs.mkdir()
        for name, text in [("nix", FAKE_NIX), *((n, FAKE_LINTER) for n in LINTERS)]:
            stub = self.stubs / name
            stub.write_text(text)
            stub.chmod(0o755)

        for name in [
            "flake.nix",
            "apps/a/default.nix",
            "apps/a/unchecked.sh",
            "tests/test_a.py",
            "ci/a.sh",
            ".github/workflows/scripts/b.sh",
        ]:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        (self.repo / "scripts").mkdir()
        shutil.copy(SCRIPT, self.repo / "scripts" / "lint.sh")
        self.git("init", "-q")
        self.git("add", ".")
        (self.repo / "untracked.py").touch()

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True)

    def lint(self, failing=""):
        return subprocess.run(
            ["bash", str(self.repo / "scripts" / "lint.sh")],
            # Not the repo: the script must find its own root.
            cwd=self.stubs,
            env={
                **os.environ,
                "PATH": f"{self.stubs}:{os.environ['PATH']}",
                "STUB_DIR": str(self.stubs),
                "FAILING": failing,
            },
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def calls(self):
        return (self.stubs / "linters.log").read_text().splitlines()

    def ran(self):
        return [line.split()[0] for line in self.calls()]

    def test_all_pass(self):
        result = self.lint()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.calls(),
            [
                "statix check .",
                "deadnix --fail .",
                "nixfmt --check apps/a/default.nix flake.nix",
                "ruff check tests/test_a.py",
                "shellcheck .github/workflows/scripts/b.sh ci/a.sh scripts/lint.sh",
            ],
        )
        self.assertEqual(
            result.stdout.splitlines(),
            [line for n in LINTERS for line in (f"::group::{n}", "::endgroup::")],
        )

    def test_any_failure_runs_the_rest_and_fails(self):
        for failing in LINTERS:
            with self.subTest(failing=failing):
                (self.stubs / "linters.log").unlink(missing_ok=True)
                self.assertEqual(self.lint(failing).returncode, 1)
                self.assertEqual(self.ran(), LINTERS)

    def test_tools_come_from_this_flake(self):
        self.lint()
        args = (self.stubs / "nix.log").read_text().split()
        self.assertEqual(args[:3], ["shell", "--inputs-from", "."])
        packages = args[3 : args.index("--command")]
        self.assertEqual(packages, [f"nixpkgs#{n}" for n in LINTERS])

    def test_ruff_writes_no_cache(self):
        self.lint()
        lines = set((self.stubs / "env.log").read_text().splitlines())
        self.assertEqual(lines, {"ruff cache off: true"})

    def test_no_files_for_a_linter_fails(self):
        self.git("rm", "-q", "--cached", "tests/test_a.py")
        result = self.lint()
        self.assertEqual(result.returncode, 1)
        self.assertIn("no tracked files match *.py; ruff did not run", result.stderr)
        self.assertEqual(self.ran(), ["statix", "deadnix", "nixfmt", "shellcheck"])

    def test_git_ls_files_failure_fails(self):
        shutil.rmtree(self.repo / ".git")
        result = self.lint()
        self.assertEqual(result.returncode, 1)
        for name in ["nixfmt", "ruff", "shellcheck"]:
            self.assertRegex(
                result.stderr, rf"git ls-files failed for .*; {name} did not run"
            )
        self.assertEqual(self.ran(), ["statix", "deadnix"])


if __name__ == "__main__":
    unittest.main()
