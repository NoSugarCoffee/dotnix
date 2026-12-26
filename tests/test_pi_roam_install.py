"""Assertions for the Pi Roam install in apps/asdf/default.nix.

The block is extracted from the module, its Nix interpolations are filled in,
and the shell runs against a fake Node tree whose npm and asdf log their calls.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MODULE = (REPO / "apps" / "asdf" / "default.nix").read_text(encoding="utf-8")
NODE = re.search(r'nodeVersion = "([^"]+)"', (REPO / "lib" / "asdf-node.nix").read_text(encoding="utf-8"))[1]
PIN = re.search(r'piRoamVersion = "([^"]+)"', MODULE)[1]
PACKAGE = "@earendil-works/pi-roam"
RESHIM = f"asdf reshim nodejs {NODE}"
INSTALL = f"npm install --global {PACKAGE}@{PIN}"

# Stands in for `node -p 'require(process.argv[1]).version' FILE`.
FAKE_NODE = f"""#!{sys.executable}
import json, sys
print(json.load(open(sys.argv[3]))["version"])
"""
FAKE_NPM = f"""#!/bin/bash
echo "npm $*" >> "$CALLS"
[ -z "$NPM_FAILS" ] || exit 1
mkdir -p "$PKG"
echo '{{"version": "{PIN}"}}' > "$PKG/package.json"
"""
FAKE_ASDF = """#!/bin/bash
echo "asdf $*" >> "$CALLS"
[ -z "$ASDF_FAILS" ] || exit 1
mkdir -p "$ASDF_DATA_DIR/shims"
touch "$ASDF_DATA_DIR/shims/pi-roam"
chmod +x "$ASDF_DATA_DIR/shims/pi-roam"
"""


def pi_roam_block() -> str:
    start = MODULE.index("# Pi Roam (the")
    end = MODULE.index("true # this subshell's own exit status", start)
    block = MODULE[start:end].replace("${nodeVersion}", NODE).replace("${piRoamVersion}", PIN)
    if "${" in block or "''" in block:
        raise AssertionError("unsubstituted nix syntax in the Pi Roam block")
    return block


class PiRoamInstallTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.calls = self.data / "calls"
        self.root = self.data / "installs" / "nodejs" / NODE
        self.package = self.root / "lib" / "node_modules" / PACKAGE
        self.shim = self.data / "shims" / "pi-roam"
        self.write_exe(self.root / "bin" / "node", FAKE_NODE)
        self.write_exe(self.root / "bin" / "npm", FAKE_NPM)
        self.write_exe(self.data / "asdf", FAKE_ASDF)

    def write_exe(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)

    def have(self, version: str, shim: bool = True) -> None:
        self.package.mkdir(parents=True)
        (self.package / "package.json").write_text(json.dumps({"version": version}), encoding="utf-8")
        if shim:
            self.write_exe(self.shim, "")

    def run_block(self, **env: str) -> tuple[list[str], subprocess.CompletedProcess[str]]:
        script = f'set +e\nnodeRoot="{self.root}"\nnpm="$nodeRoot/bin/npm"\nasdf="{self.data}/asdf"\n{pi_roam_block()}\ntrue\n'
        base = {
            "PATH": "/usr/bin:/bin",
            "ASDF_DATA_DIR": str(self.data),
            "CALLS": str(self.calls),
            "PKG": str(self.package),
        }
        result = subprocess.run(["bash", "-c", script], env=base | env, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls.read_text(encoding="utf-8").splitlines() if self.calls.exists() else []
        return calls, result

    def test_fresh_install_then_no_op(self) -> None:
        calls, result = self.run_block()
        self.assertEqual(calls, [INSTALL, RESHIM])
        self.assertEqual(result.stderr, "")
        self.assertTrue(self.shim.exists())
        self.assertEqual(self.run_block()[0], calls)

    def test_another_version_is_replaced_by_the_pin(self) -> None:
        self.have("0.0.1")
        self.assertEqual(self.run_block()[0], [INSTALL, RESHIM])

    def test_missing_shim_only_reshims(self) -> None:
        self.have(PIN, shim=False)
        self.assertEqual(self.run_block()[0], [RESHIM])

    def test_failed_install_warns_and_continues(self) -> None:
        calls, result = self.run_block(NPM_FAILS="1")
        self.assertEqual(calls, [INSTALL])
        self.assertRegex(result.stderr, r"(?m)^warning: asdfLanguages: npm install .*pi-roam")

    def test_failed_reshim_warns_and_continues(self) -> None:
        self.have(PIN, shim=False)
        _, result = self.run_block(ASDF_FAILS="1")
        self.assertRegex(result.stderr, r"(?m)^warning: asdfLanguages: asdf reshim")

    def test_dry_run_changes_nothing(self) -> None:
        calls, result = self.run_block(DRY_RUN_CMD="echo")
        self.assertEqual(calls, [])
        self.assertIn(f"install --global {PACKAGE}@{PIN}", result.stdout)
        self.assertFalse(self.package.exists())

    def test_missing_npm_is_skipped(self) -> None:
        (self.root / "bin" / "npm").unlink()
        self.assertEqual(self.run_block()[0], [])

    def test_repo_pins_the_same_node(self) -> None:
        self.assertEqual((REPO / ".tool-versions").read_text(encoding="utf-8").strip(), f"nodejs {NODE}")


if __name__ == "__main__":
    unittest.main()
