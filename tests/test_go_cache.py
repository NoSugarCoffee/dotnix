import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SOURCE = Path(__file__).resolve().parents[1] / "apps/asdf"
spec = importlib.util.spec_from_file_location("go_cache", SOURCE / "go_cache.py")
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)


class GoCacheTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / "cache"
        self.bucket = self.root / "00"
        self.bucket.mkdir(parents=True)

    def test_budget(self):
        paths = [self.bucket / f"{i:064x}-d" for i in range(6)]
        for i, path in enumerate(paths):
            path.write_bytes(os.urandom(4096))
            os.utime(path, (1000 + i, 1000 + i))
        size = paths[0].stat().st_blocks * 512
        self.assertGreater(size, 0)
        self.assertEqual((cache.HIGH, cache.LOW, cache.RESERVE), (50e9, 30e9, 80e9))
        with patch.multiple(cache, HIGH=6 * size, LOW=3 * size):
            self.assertTrue(cache.trim(self.root, cache.RESERVE, False)["trigger"])
            self.assertTrue(all(p.exists() for p in paths))
            result = cache.trim(self.root, cache.RESERVE, True)
            self.assertEqual(result["bytes_removed"], 3 * size)
            self.assertEqual([p.exists() for p in paths], [False] * 3 + [True] * 3)
            self.assertFalse(cache.trim(self.root, cache.RESERVE, True)["trigger"])
            self.assertEqual(cache.trim(self.root, cache.RESERVE - size, True)["bytes_removed"], size)

    def test_only_go_entries(self):
        keep = self.home / "keep"
        keep.write_bytes(os.urandom(4096))
        (self.bucket / ("0" * 64 + "-a")).symlink_to(keep)
        (self.root / "10").symlink_to(self.home, target_is_directory=True)
        outside = self.home / ("10" * 32 + "-d")
        outside.write_bytes(os.urandom(4096))
        exe_dir = self.bucket / ("0" * 64 + "-d")
        exe_dir.mkdir()
        exe = exe_dir / "command"
        exe.write_bytes(os.urandom(4096))
        exe.chmod(0o700)
        unrelated = self.bucket / "notes"
        unrelated.touch()
        invalid = self.bucket / ("00" + "a" * 62 + "-d")
        invalid.mkdir()
        (invalid / "link").symlink_to(exe)
        self.assertEqual(len(list(cache.entries(self.root))), 1)
        cache.trim(self.root, 0, True)
        self.assertFalse(exe_dir.exists())
        self.assertTrue(all(p.exists() for p in (outside, keep, unrelated, invalid)))

    def test_all_workspaces_and_live_lock(self):
        base = self.home / ".local/share/dotnix/go"
        (base / "bin").mkdir(parents=True)
        wrapper = base / "bin/go"
        shutil.copy(SOURCE / "go", wrapper)
        helper = base / "cache.py"
        shutil.copy(SOURCE / "go_cache.py", helper)
        alias = self.home / "alias"
        alias.mkdir()
        (alias / "go").symlink_to(wrapper)
        tool = self.home / "go"
        tool.write_text('#!/bin/sh\necho "$GOFLAGS|$GOCACHE|$*"\nif [ "$1" = wait ]; then read -r line; fi\n')
        tool.chmod(0o700)
        env = dict(
            os.environ, HOME=str(self.home), PATH=f"{alias}:{base}/bin:{self.home}:{os.environ['PATH']}"
        )
        for key in ("GOFLAGS", "GOCACHE"):
            env.pop(key, None)

        def run(*args, **override):
            return subprocess.check_output(
                ["go", *args], cwd=self.home, env={**env, **override}, text=True
            ).strip()

        self.assertEqual(
            run("test", "./...", GOFLAGS="-race -trimpath=false", GOCACHE="/custom"),
            "-race -trimpath=false|/custom|test ./...",
        )
        self.assertEqual(run("build", GOFLAGS="-race").split("|")[0], "-race -trimpath")
        expected = (
            self.home / ("Library/Caches" if sys.platform == "darwin" else ".cache") / "dotnix-go-build"
        )
        with subprocess.Popen(
            ["go", "wait"], cwd=self.home, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        ) as proc:
            try:
                self.assertEqual(proc.stdout.readline().strip(), f"-trimpath|{expected}|wait")
                self.assertEqual(run("-C", "another", "build"), f"-trimpath|{expected}|-C another build")
                result = subprocess.check_output([sys.executable, helper, "--apply"], env=env)
                self.assertEqual(json.loads(result)["status"], "deferred_busy")
            finally:
                proc.communicate("\n", timeout=5)
        report = subprocess.run([sys.executable, helper, "--needed"], env=env, capture_output=True)
        self.assertEqual(report.returncode, 1)
        self.assertEqual(json.loads(report.stdout)["status"], "idle")
