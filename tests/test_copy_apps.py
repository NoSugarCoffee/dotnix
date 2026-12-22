"""Sandbox the generated copyApps block against fake bundles.

CI runs this via `python3 -m unittest discover`. Requires `rsync` on PATH
(present on ubuntu-latest and in the lint nix shell). Sentinel fixtures
match home.nix: xattr `home-manager.copied` on Darwin, a hidden file elsewhere.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
HOME_NIX = REPO / "home.nix"

# Same split as home.nix: Darwin uses an xattr on the .app directory (a file
# inside the bundle would break a notarized seal); elsewhere a hidden file.
IS_DARWIN = sys.platform == "darwin"
SENTINEL_ATTR = "home-manager.copied"
SENTINEL_FILE = ".home-manager-copied"


def nix_unescape(s: str) -> str:
    return s.replace("'''", "''").replace("''$", "$").replace("''\\", "\\")


def nix_dedent(s: str) -> str:
    lines = s.split("\n")
    indents = [len(line) - len(line.lstrip(" ")) for line in lines if line.strip()]
    strip = min(indents) if indents else 0
    return "\n".join(line[strip:] if len(line) >= strip else line for line in lines)


def extract_copyapps_block() -> str:
    home_nix = HOME_NIX.read_text()
    start = home_nix.index('lib.hm.dag.entryAfter [ "installPackages" "linkGeneration" ] \'\'')
    start = home_nix.index("\n", start) + 1
    end = home_nix.index("\n      ''", start)
    block = nix_dedent(nix_unescape(home_nix[start:end]))
    block = re.sub(
        r"targetFolder=\$\{lib\.escapeShellArg config\.targets\.darwin\.copyApps\.directory\}",
        "targetFolder=$TARGET_FOLDER",
        block,
        count=1,
    )
    block = re.sub(
        r"markerFolder=\$\{lib\.escapeShellArg \"\$\{config\.xdg\.stateHome\}/home-manager/copied-apps\"\}",
        "markerFolder=$MARKER_FOLDER",
        block,
        count=1,
    )
    block = re.sub(
        r"systemFolder=/Applications",
        "systemFolder=$SYSTEM_FOLDER",
        block,
        count=1,
    )
    block = re.sub(
        r"systemMarkerFolder=\$\{lib\.escapeShellArg \"\$\{config\.xdg\.stateHome\}/home-manager/copied-system-apps\"\}",
        "systemMarkerFolder=$SYSTEM_MARKER_FOLDER",
        block,
        count=1,
    )
    block = re.sub(
        r"sourceFolder=\$\{.*?\}/Applications",
        "sourceFolder=$SOURCE_FOLDER",
        block,
        count=1,
        flags=re.S,
    )
    leftover = [m for m in re.findall(r"\$\{[^}]+\}", block) if m.startswith("${lib.") or "pkgs." in m]
    leftover = [m for m in leftover if m != "${lib.getExe pkgs.rsync}"]
    if leftover:
        raise AssertionError(f"unsubstituted nix interpolations: {leftover}")
    if block.count("${lib.getExe pkgs.rsync}") != 3:
        raise AssertionError("expected 3 rsync interpolations in copyApps")
    return block


def plist_xml(bundle_id: str) -> str:
    return textwrap.dedent(
        f"""\
        <?xml version="1.0" encoding="UTF-8"?>
        <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
        <plist version="1.0">
        <dict>
          <key>CFBundleIdentifier</key>
          <string>{bundle_id}</string>
        </dict>
        </plist>
        """
    )


class CopyAppsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rsync = shutil.which("rsync")
        if not cls.rsync:
            raise unittest.SkipTest("rsync is required for copyApps sandbox tests")
        # The block uses `[[ -v DRY_RUN ]]` (bash >= 4.2), which activation
        # always gets from Nix. macOS's /bin/bash is 3.2 and fails every test
        # with "conditional binary operator expected"; `just test` brings bash 5.
        bash_version = subprocess.run(
            ["bash", "-c", 'echo "${BASH_VERSINFO[0]} ${BASH_VERSINFO[1]}"'],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        if tuple(map(int, bash_version)) < (4, 2):
            raise unittest.SkipTest(
                f"bash {'.'.join(bash_version)} on PATH is older than 4.2; run `just test`"
            )
        cls.block = extract_copyapps_block()

    def setUp(self) -> None:
        self.box = Path(tempfile.mkdtemp(prefix="copyapps-"))
        self.addCleanup(shutil.rmtree, self.box, ignore_errors=True)
        self.source = self.box / "source" / "Applications"
        self.hm = self.box / "Home Manager Apps"
        self.apps = self.box / "Applications"
        self.markers = self.box / "state" / "copied-apps"
        self.sys_markers = self.box / "state" / "copied-system-apps"
        self.home = self.box / "home"
        for path in (self.source, self.hm, self.apps, self.markers, self.sys_markers, self.home):
            path.mkdir(parents=True)

    def env(self) -> dict[str, str]:
        env = os.environ.copy()
        env.update(
            {
                "TARGET_FOLDER": str(self.hm),
                "MARKER_FOLDER": str(self.markers),
                "SYSTEM_FOLDER": str(self.apps),
                "SYSTEM_MARKER_FOLDER": str(self.sys_markers),
                "SOURCE_FOLDER": str(self.source),
                "HOME": str(self.home),
            }
        )
        return env

    def write_script(self, rsync: str, name: str = "copyapps.sh") -> Path:
        text = self.block.replace("${lib.getExe pkgs.rsync}", rsync)
        path = self.box / name
        path.write_text(text)
        return path

    def make_app(
        self,
        dest: Path,
        *,
        ext: bool = True,
        bundle_id: str = "com.example.extapp",
        payload: str = "store-bytes\n",
    ) -> Path:
        macos = dest / "Contents" / "MacOS"
        macos.mkdir(parents=True)
        (macos / "app").write_text(payload)
        (dest / "Contents" / "Info.plist").write_text(plist_xml(bundle_id))
        if ext:
            sysext = dest / "Contents" / "Library" / "SystemExtensions"
            sysext.mkdir(parents=True)
            (sysext / "fake.systemextension").write_text("ext\n")
        return dest

    def stamp(self, app: Path, value: str = "store") -> None:
        if IS_DARWIN:
            subprocess.run(
                ["/usr/bin/xattr", "-w", SENTINEL_ATTR, value, str(app)],
                check=True,
            )
        else:
            (app / SENTINEL_FILE).write_text(value)

    def has_sentinel(self, app: Path) -> bool:
        if IS_DARWIN:
            result = subprocess.run(
                ["/usr/bin/xattr", "-p", SENTINEL_ATTR, str(app)],
                capture_output=True,
                check=False,
            )
            return result.returncode == 0
        return (app / SENTINEL_FILE).exists()

    def strip_sentinel_snippet(self) -> str:
        """Bash that drops the dest sentinel after a successful rsync."""
        if IS_DARWIN:
            return (
                'dest="${@: -1}"\n'
                f'/usr/bin/xattr -d {SENTINEL_ATTR} "$dest" >/dev/null 2>&1 || true\n'
            )
        return 'dest="${@: -1}"\nrm -f "$dest/' + SENTINEL_FILE + '"\n'

    def run_copyapps(self, script: Path | None = None) -> subprocess.CompletedProcess[str]:
        if script is None:
            script = self.write_script(self.rsync)
        runner = self.box / "run.sh"
        runner.write_text(
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            'run() { if [[ -v DRY_RUN ]]; then echo "$@"; else "$@"; fi; }\n'
            f"source {script}\n"
        )
        return subprocess.run(
            ["bash", str(runner)],
            cwd=self.box,
            env=self.env(),
            text=True,
            capture_output=True,
            check=False,
        )

    def run_with_held_worker(self, setup: str, rsync: str, ready: Path) -> int:
        stale = self.make_app(self.hm / "Stale.app", ext=False)
        script = self.write_script(rsync)
        runner = f"""
            set -euo pipefail
            run() {{ "$@"; }}
            hold() {{
                touch blocked
                until [[ -e release ]]; do sleep 0.02; done
            }}
            {setup}
            source "{script}"
        """
        with subprocess.Popen(["bash", "-c", runner], cwd=self.box, env=self.env(), stderr=subprocess.DEVNULL) as parent:
            try:
                deadline = time.monotonic() + 10
                while not ((self.box / "blocked").exists() and ready.exists()):
                    self.assertIsNone(parent.poll(), "activation exited before the workers started")
                    self.assertLess(time.monotonic(), deadline, "workers did not reach the barrier")
                    time.sleep(0.02)
                with self.assertRaises(subprocess.TimeoutExpired):
                    parent.wait(timeout=0.25)
                self.assertTrue(stale.exists(), "cleanup raced the blocked worker")
            finally:
                (self.box / "release").touch()
            return parent.wait(timeout=10)

    @patch.dict(os.environ, DOTNIX_PARALLEL_ACTIVATION="1")
    def test_parallel_copy_waits_for_all_user_and_system_bundles(self) -> None:
        for i in range(7):
            self.make_app(self.source / f"App {i}.app", ext=bool(i % 2))
        setup = f"""
            delayed_rsync() {{
                if [[ ${{@: -1}} == */"App 3.app" ]]; then hold; fi
                "{self.rsync}" "$@"
            }}
        """
        self.assertEqual(self.run_with_held_worker(setup, "delayed_rsync", self.markers / "App 6.app"), 0)
        self.assertFalse((self.hm / "Stale.app").exists())
        for i in range(7):
            name = f"App {i}.app"
            app = (self.apps if i % 2 else self.hm) / name
            self.assertEqual((app / "Contents/MacOS/app").read_text(), "store-bytes\n")
            self.assertEqual(self.has_sentinel(app), bool(i % 2))
            marker = (self.sys_markers if i % 2 else self.markers) / name
            self.assertEqual(marker.read_text(), str((self.source / name).resolve()))

    @patch.dict(os.environ, DOTNIX_PARALLEL_ACTIVATION="1")
    def test_parallel_copy_failure_blocks_cleanup(self) -> None:
        self.make_app(self.source / "Broken.app", ext=False)
        setup = """
            asdfInstallPending=1
            installAsdfLanguages() { hold; touch installed; }
            failing_rsync() { touch failed; return 1; }
        """
        self.assertNotEqual(self.run_with_held_worker(setup, "failing_rsync", self.box / "failed"), 0)
        self.assertTrue((self.box / "installed").exists())
        self.assertTrue((self.hm / "Stale.app").exists())
        self.assertFalse((self.markers / "Broken.app").exists())

    def test_app_without_extension_stays_in_target_folder(self) -> None:
        self.make_app(self.source / "Plain.app", ext=False, bundle_id="com.example.plain")
        result = self.run_copyapps()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.hm / "Plain.app").exists())
        self.assertFalse((self.apps / "Plain.app").exists())

    def test_hand_installed_without_sidecar_is_left_alone(self) -> None:
        self.make_app(self.source / "ExtApp.app")
        dest = self.make_app(self.apps / "ExtApp.app", payload="HAND-INSTALLED\n")
        result = self.run_copyapps()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((dest / "Contents" / "MacOS" / "app").read_text(), "HAND-INSTALLED\n")
        self.assertFalse((self.sys_markers / "ExtApp.app").exists())
        self.assertFalse(self.has_sentinel(dest))
        self.assertEqual((self.hm / "ExtApp.app" / "Contents" / "MacOS" / "app").read_text(), "store-bytes\n")

    def test_adopt_stamp_failure_keeps_bundle_drops_sidecar(self) -> None:
        self.make_app(self.source / "ExtApp.app", bundle_id="io.tailscale.ipn.macsys")
        dest = self.make_app(
            self.apps / "ExtApp.app",
            bundle_id="io.tailscale.ipn.macsys",
            payload="MAIN-SIDE-CAR\n",
        )
        (self.sys_markers / "ExtApp.app").write_text("/nix/store/old-main-copy")
        # Force writeCopySentinel to fail on every platform: chmod 555 blocks
        # creating the Linux sentinel file, but Darwin xattr -w can still
        # succeed on an owner-r-x directory.
        text = self.block.replace("${lib.getExe pkgs.rsync}", self.rsync)
        text = re.sub(
            r"writeCopySentinel\(\) \{.*?\n\}",
            "writeCopySentinel() { return 1; }",
            text,
            count=1,
            flags=re.S,
        )
        script = self.box / "fail-stamp.sh"
        script.write_text(text)
        result = self.run_copyapps(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("failed to stamp", result.stderr)
        self.assertTrue(dest.is_dir(), "stamp failure must not rm -rf the /Applications bundle")
        self.assertEqual((dest / "Contents" / "MacOS" / "app").read_text(), "MAIN-SIDE-CAR\n")
        self.assertFalse((self.sys_markers / "ExtApp.app").exists())
        self.assertFalse(self.has_sentinel(dest))
        self.assertEqual((self.hm / "ExtApp.app" / "Contents" / "MacOS" / "app").read_text(), "store-bytes\n")

    def test_sidecar_only_same_bundle_id_is_adopted(self) -> None:
        self.make_app(self.source / "ExtApp.app", bundle_id="io.tailscale.ipn.macsys")
        dest = self.make_app(
            self.apps / "ExtApp.app",
            bundle_id="io.tailscale.ipn.macsys",
            payload="MAIN-SIDE-CAR\n",
        )
        (self.sys_markers / "ExtApp.app").write_text("/nix/store/old-main-copy")
        result = self.run_copyapps()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("adopting sidecar-only", result.stderr)
        self.assertEqual((dest / "Contents" / "MacOS" / "app").read_text(), "store-bytes\n")
        self.assertTrue(self.has_sentinel(dest))
        self.assertTrue((self.sys_markers / "ExtApp.app").exists())

    def test_hand_replace_different_bundle_id_keeps_bundle_drops_sidecar(self) -> None:
        self.make_app(self.source / "ExtApp.app", bundle_id="io.tailscale.ipn.macsys")
        dest = self.make_app(
            self.apps / "ExtApp.app",
            bundle_id="com.hand.replaced",
            payload="HAND-REPLACED\n",
        )
        (self.sys_markers / "ExtApp.app").write_text("/nix/store/old-main-copy")
        result = self.run_copyapps()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((dest / "Contents" / "MacOS" / "app").read_text(), "HAND-REPLACED\n")
        self.assertFalse((self.sys_markers / "ExtApp.app").exists())
        self.assertFalse(self.has_sentinel(dest))
        self.assertEqual((self.hm / "ExtApp.app" / "Contents" / "MacOS" / "app").read_text(), "store-bytes\n")

    def test_interrupted_copy_with_sentinel_no_sidecar_is_recovered(self) -> None:
        self.make_app(self.source / "ExtApp.app")
        dest = self.make_app(self.apps / "ExtApp.app", payload="PARTIAL\n")
        self.stamp(dest, "partial-store")
        result = self.run_copyapps()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((dest / "Contents" / "MacOS" / "app").read_text(), "store-bytes\n")
        self.assertTrue((self.sys_markers / "ExtApp.app").exists())
        self.assertTrue(self.has_sentinel(dest))

    def test_rsync_failure_falls_back_without_aborting(self) -> None:
        self.make_app(self.source / "ExtApp.app")
        dest = self.make_app(self.apps / "ExtApp.app", payload="OLD-OWNED\n")
        self.stamp(dest, "old-store")
        (self.sys_markers / "ExtApp.app").write_text("old-store")
        wrapper = self.box / "failing-rsync"
        wrapper.write_text(
            "#!/usr/bin/env bash\n"
            f'if [[ "$*" == *{self.apps}* ]]; then\n'
            '  echo "simulated rsync failure to system folder" >&2\n'
            "  exit 1\n"
            "fi\n"
            f'exec "{self.rsync}" "$@"\n'
        )
        wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
        result = self.run_copyapps(self.write_script(str(wrapper), "fail.sh"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("falling back", result.stderr)
        self.assertEqual((dest / "Contents" / "MacOS" / "app").read_text(), "OLD-OWNED\n")
        self.assertEqual((self.hm / "ExtApp.app" / "Contents" / "MacOS" / "app").read_text(), "store-bytes\n")

    def test_rsync_that_strips_sentinel_is_restamped(self) -> None:
        self.make_app(self.source / "ExtApp.app")
        wrapper = self.box / "stripping-rsync"
        wrapper.write_text(
            "#!/usr/bin/env bash\n"
            f'"{self.rsync}" "$@"\n'
            "status=$?\n"
            f"{self.strip_sentinel_snippet()}"
            "exit $status\n"
        )
        wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
        result = self.run_copyapps(self.write_script(str(wrapper), "strip.sh"))
        self.assertEqual(result.returncode, 0, result.stderr)
        dest = self.apps / "ExtApp.app"
        self.assertEqual((dest / "Contents" / "MacOS" / "app").read_text(), "store-bytes\n")
        self.assertTrue(self.has_sentinel(dest))
        self.assertTrue((self.sys_markers / "ExtApp.app").exists())

    def test_cleanup_removes_sentinel_without_sidecar_when_package_gone(self) -> None:
        self.make_app(self.source / "Other.app", ext=False, bundle_id="com.example.other")
        orphan = self.make_app(self.apps / "ExtApp.app")
        self.stamp(orphan, "orphan")
        result = self.run_copyapps()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(orphan.exists())
        self.assertTrue((self.hm / "Other.app").exists())

    def test_cua_driver_stamp_in_applications_is_not_swept(self) -> None:
        # apps/cua-driver owns /Applications/CuaDriver.app and stamps it.
        # copyApps must not treat that stamp as a leftover system-extension app.
        self.make_app(self.source / "Other.app", ext=False, bundle_id="com.example.other")
        kept = self.make_app(self.apps / "CuaDriver.app", ext=False, bundle_id="com.trycua.driver", payload="OURS\n")
        self.stamp(kept, "/nix/store/cua-driver/Applications/CuaDriver.app")
        duplicate = self.make_app(
            self.hm / "CuaDriver.app",
            ext=False,
            bundle_id="com.trycua.driver",
            payload="HOME-MANAGER-APPS\n",
        )
        result = self.run_copyapps()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(kept.is_dir())
        self.assertEqual((kept / "Contents" / "MacOS" / "app").read_text(), "OURS\n")
        self.assertFalse(duplicate.exists())


if __name__ == "__main__":
    unittest.main()
