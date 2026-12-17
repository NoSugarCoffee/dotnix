"""The /Library/Input Methods copy must not replace a bundle home-manager did not stamp."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MODULE = REPO / "apps" / "doubaoime" / "default.nix"

IS_DARWIN = sys.platform == "darwin"
SENTINEL_ATTR = "home-manager.copied"
SENTINEL_FILE = ".home-manager-copied"


def nix_dedent(s: str) -> str:
    lines = s.split("\n")
    indents = [len(line) - len(line.lstrip(" ")) for line in lines if line.strip()]
    strip = min(indents) if indents else 0
    return "\n".join(line[strip:] if len(line) >= strip else line for line in lines)


def extract_activation() -> str:
    text = MODULE.read_text()
    marker = text.index("sourceApp=")
    start = text.rfind("\n", 0, marker) + 1
    end = text.index("\n", text.index("''", marker))
    block = text[start:end]
    closer = block.rfind("''")
    if closer < 0:
        raise AssertionError("activation string terminator not found")
    return nix_dedent(block[:closer])


def stamp(app: Path, value: str) -> None:
    if IS_DARWIN:
        subprocess.run(["/usr/bin/xattr", "-w", SENTINEL_ATTR, value, str(app)], check=True)
    else:
        (app / SENTINEL_FILE).write_text(value)


def has_sentinel(app: Path) -> bool:
    if IS_DARWIN:
        return (
            subprocess.run(
                ["/usr/bin/xattr", "-p", SENTINEL_ATTR, str(app)],
                capture_output=True,
            ).returncode
            == 0
        )
    return (app / SENTINEL_FILE).is_file()


class DoubaoImeActivationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        bash_version = subprocess.run(
            ["bash", "-c", 'echo "${BASH_VERSINFO[0]} ${BASH_VERSINFO[1]}"'],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        if tuple(map(int, bash_version)) < (4, 2):
            raise unittest.SkipTest(f"bash {'.'.join(bash_version)} on PATH is older than 4.2")
        cls.block = extract_activation()

    def setUp(self) -> None:
        self.box = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.box, ignore_errors=True)
        self.store = self.box / "store" / "DoubaoIme.app"
        self.store.mkdir(parents=True)
        (self.store / "Contents" / "MacOS").mkdir(parents=True)
        (self.store / "Contents" / "MacOS" / "DoubaoIme").write_text("store\n")
        self.input_methods = self.box / "Library" / "Input Methods"
        self.input_methods.mkdir(parents=True)
        self.marker = self.box / "state" / "doubaoime-app-source"
        self.marker.parent.mkdir()
        self.dest = self.input_methods / "DoubaoIme.app"

    def default_stubs(self) -> dict[str, str]:
        return {
            "sudo": (
                'case "$1" in -v|-n) exit 0 ;; esac\n'
                'exec "$@"\n'
            ),
            "ditto": 'cp -a "$1" "$2"\n',
            "codesign": "exit 0\n",
            "pkill": "exit 0\n",
            "chown": "exit 0\n",
            "chmod": "exit 0\n",
            "xattr": "exit 0\n",
        }

    def run_activation(
        self,
        stubs: dict[str, str] | None = None,
        *,
        dry_run: bool = False,
        use_sudo_stub: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        script = self.box / "activate.sh"
        text = self.block
        text = text.replace(
            'sourceApp=${lib.escapeShellArg "${doubaoime}/Applications/DoubaoIme.app"}',
            f"sourceApp={self.store}",
        )
        text = text.replace(
            'dest=${lib.escapeShellArg "/Library/Input Methods/DoubaoIme.app"}',
            f'dest="{self.dest}"',
        )
        text = text.replace(
            'marker=${lib.escapeShellArg "${config.xdg.stateHome}/home-manager/doubaoime-app-source"}',
            f"marker={self.marker}",
        )
        env = os.environ.copy()
        merged = dict(self.default_stubs()) if use_sudo_stub else {}
        if stubs:
            merged.update(stubs)
        if merged:
            stubdir = self.box / "bin"
            stubdir.mkdir()
            for name, body in merged.items():
                path = stubdir / name
                path.write_text(f"#!/bin/sh\n{body}")
                path.chmod(0o755)
                text = text.replace(f"/usr/bin/{name}", name)
            text = text.replace("/bin/chmod", "chmod")
            sudo_stub = stubdir / "sudo"
            patched: list[str] = []
            for line in text.splitlines():
                if "warnEcho" in line or re.search(r'^\s*echo ', line):
                    patched.append(line)
                else:
                    patched.append(re.sub(r"\bsudo\b", str(sudo_stub), line))
            text = "\n".join(patched)
            env["PATH"] = f"{stubdir}{os.pathsep}{env.get('PATH', '')}"
        if "${" in text:
            raise AssertionError(f"activation still has nix syntax:\n{text}")
        script.write_text(text)
        runner = self.box / "run.sh"
        dry = "DRY_RUN=1\nDRY_RUN_CMD=echo" if dry_run else "DRY_RUN_CMD="
        runner.write_text(
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            f"{dry}\n"
            "warnEcho() { echo \"$@\" >&2; }\n"
            f"source {script}\n"
        )
        return subprocess.run(
            ["bash", str(runner)],
            cwd=self.box,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def make_installed(self, payload: str) -> None:
        macos = self.dest / "Contents" / "MacOS"
        macos.mkdir(parents=True, exist_ok=True)
        (macos / "DoubaoIme").write_text(payload)

    def test_unstamped_app_is_left_in_place(self) -> None:
        self.dest.mkdir()
        (self.dest / "upstream").write_text("1")
        result = self.run_activation(use_sudo_stub=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("was not placed by home-manager", result.stderr)
        self.assertEqual((self.dest / "upstream").read_text(), "1")
        self.assertFalse(has_sentinel(self.dest))

    def test_dry_run_previews_install(self) -> None:
        result = self.run_activation(dry_run=True, use_sudo_stub=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would install", result.stderr)

    def test_stamped_app_is_replaced_when_the_store_path_changes(self) -> None:
        self.make_installed("OLD\n")
        stamp(self.dest, "old-store")
        self.marker.symlink_to(self.box / "old-store")
        result = self.run_activation()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.dest / "Contents" / "MacOS" / "DoubaoIme").read_text(), "store\n")
        self.assertEqual(os.readlink(self.marker), str(self.store))
        self.assertTrue(has_sentinel(self.dest))
        backup = self.input_methods / ".DoubaoIme.app.hm-backup"
        self.assertFalse(backup.exists())

    def test_stamped_app_is_left_in_place_when_codesign_fails(self) -> None:
        self.make_installed("OURS\n")
        stamp(self.dest, "old-store")
        self.marker.symlink_to(self.box / "old-store")
        result = self.run_activation(stubs={"codesign": "echo verify-failed >&2\nexit 1\n"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("signature verification", result.stderr)
        self.assertEqual((self.dest / "Contents" / "MacOS" / "DoubaoIme").read_text(), "OURS\n")
        self.assertTrue(self.dest.is_dir())


if __name__ == "__main__":
    unittest.main()