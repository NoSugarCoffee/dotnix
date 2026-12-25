"""The CI layer checks in ci/: activation log scan, smoke checks, Chinese summary."""

from __future__ import annotations

import contextlib
import io
import os
import plistlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "ci"))

import activation_log  # noqa: E402
import changed_paths  # noqa: E402
import report  # noqa: E402
import smoke  # noqa: E402

# Captured from the macOS CI activation before #389 fixed pi's PATH.
PI_WITHOUT_NPM = """\
Activating piPackages
Installing npm:pi-a2a-adaptor...
Error: Executable not found in $PATH: "npm"
warning: piPackages: failed to install npm:pi-a2a-adaptor
Activating piManagedSettings
"""


class QuietTest(unittest.TestCase):
    """The checks print GitHub `::error` commands; in the lint job's log those
    would become annotations on a passing run, so tests swallow stdout."""

    def setUp(self) -> None:
        quiet = contextlib.redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)


class ActivationLogTest(QuietTest):
    def allowlist(self) -> list:
        return activation_log.load_allowlist(REPO / "ci" / "activation-allowlist.txt")

    def test_pi_without_npm_fails(self) -> None:
        failures = activation_log.find_failures(PI_WITHOUT_NPM.splitlines(), self.allowlist())
        self.assertEqual(
            failures,
            ['Error: Executable not found in $PATH: "npm"', "warning: piPackages: failed to install npm:pi-a2a-adaptor"],
        )

    def test_clean_log_passes(self) -> None:
        lines = ["Activating linkGeneration", "copying Albert.app to /x...", "npm warn install-scripts note"]
        self.assertEqual(activation_log.find_failures(lines, self.allowlist()), [])

    def test_allowlisted_keychain_warning_passes(self) -> None:
        line = (
            "warning: no login keychain at /Users/u/Library/Keychains/login.keychain-db; "
            "leaving kitty.app ad-hoc signed (privacy grants may not survive future rebuilds)"
        )
        self.assertEqual(activation_log.find_failures([line], self.allowlist()), [])

    def test_colour_codes_do_not_hide_a_warning(self) -> None:
        line = "\x1b[1;35mwarning: cua-driver: copying CuaDriver.app to /Applications failed\x1b[0m"
        self.assertEqual(len(activation_log.find_failures([line], [])), 1)

    def test_main_writes_reason(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "a.log"
            log.write_text(PI_WITHOUT_NPM)
            reason = Path(tmp) / "r.txt"
            self.assertEqual(activation_log.main([str(log), "--reason", str(reason)]), 1)
            self.assertIn("npm", reason.read_text())
            self.assertIn("另有 1 处", reason.read_text())


class BuildReasonTest(unittest.TestCase):
    def test_missing_option(self) -> None:
        log = "error: The option `programs.zsh.enabel' does not exist. Definition values:"
        self.assertEqual(report.build_reason(log), "配置里用了不存在的设置项 programs.zsh.enabel")

    def test_failed_builder(self) -> None:
        log = (
            "error: builder for '/nix/store/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-ideaIU-2026.2.4.tar.gz.drv' failed with exit code 1\n"
            "error: Cannot build '/nix/store/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-home-manager-path.drv'."
        )
        self.assertEqual(report.build_reason(log), "软件包 ideaIU-2026.2.4.tar.gz 下载或编译失败")

    def test_hash_mismatch_wins_over_builder(self) -> None:
        log = (
            "error: builder for '/nix/store/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-x.zip.drv' failed\n"
            "error: hash mismatch in fixed-output derivation '/nix/store/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-x.zip.drv':"
        )
        self.assertIn("下载到的文件和记录的不一致", report.build_reason(log))

    def test_unknown_error_is_quoted(self) -> None:
        self.assertIn("something odd", report.build_reason("error: something odd happened"))


class LayersTest(unittest.TestCase):
    def test_activation_failure_blocks_works(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "activate.txt").write_text("安装过程中有步骤报错：x\n")
            layers = report.job_layers(
                "macos", {"newbuilds": "skipped", "build": "success", "activate": "failure", "works": "skipped"}, Path(tmp)
            )
        self.assertEqual(layers["2"]["status"], "success")
        self.assertEqual(layers["3"], {"status": "failure", "reason": "安装过程中有步骤报错：x"})
        self.assertEqual(layers["4"]["status"], "skipped")
        self.assertIn("上一层失败", layers["4"]["reason"])

    def test_newbuilds_failure_is_layer_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "newbuilds.txt").write_text("这次依赖更新后，有软件在缓存里还没有\n")
            layers = report.job_layers("macos", {"newbuilds": "failure", "build": "skipped"}, Path(tmp))
        self.assertEqual(layers["2"]["status"], "failure")
        self.assertIn("缓存", layers["2"]["reason"])

    def test_lint_names_failed_steps(self) -> None:
        outcomes = {"test": "success", "lint": "failure", "flakecheck": "success", "eval": "failure", "bootstrap": "success"}
        layer = report.job_layers("lint", outcomes, Path("/nonexistent"))["1"]
        self.assertEqual(layer["status"], "failure")
        self.assertIn("格式", layer["reason"])
        self.assertIn("配置生成不出来", layer["reason"])

    def test_table_names_first_failed_layer(self) -> None:
        lint = {"1": {"status": "success", "reason": ""}}
        ok = {"status": "success", "reason": ""}
        systems = {
            "macos": {"2": ok, "3": ok, "4": ok},
            "linux": {"2": ok, "3": {"status": "failure", "reason": "a|b"}, "4": {"status": "skipped", "reason": "上一层失败，没有运行"}},
        }
        table = report.render_table(lint, systems, full_build=False, weekly=False)
        self.assertIn("第 3 层（安装）", table)
        self.assertIn("Linux：a\\|b", table)
        self.assertIn("PR 快速版", table)

    def test_table_all_green(self) -> None:
        ok = {"status": "success", "reason": ""}
        both = {"2": ok, "3": ok, "4": ok}
        table = report.render_table({"1": ok}, {"macos": both, "linux": both}, full_build=True, weekly=False)
        self.assertIn("✅ 这套配置能在一台新机器上装好", table)

    def test_table_with_a_leg_that_never_ran_is_not_green(self) -> None:
        ok = {"status": "success", "reason": ""}
        table = report.render_table(
            {"1": ok}, {"macos": {"2": ok, "3": ok, "4": ok}, "linux": {}}, full_build=True, weekly=False
        )
        self.assertNotIn("✅ 这套配置", table)
        self.assertIn("⚪", table)
        self.assertIn("Linux ⏭ 未运行", table)
        self.assertNotIn("5 升级", table)

    def test_weekly_table_has_upgrade_row(self) -> None:
        ok = {"status": "success", "reason": ""}
        layers = {"2": ok, "3": ok, "4": ok, "5": {"status": "failure", "reason": "从上周的配置（abc1234）升级时：x"}}
        table = report.render_table({"1": ok}, {"macos": layers, "linux": layers}, full_build=True, weekly=True)
        self.assertIn("第 5 层（升级）", table)

    def test_upgrade_with_nothing_to_upgrade_from_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "upgrade.skipped.txt").write_text("上周的配置现在已经构建不出来\n")
            outcomes = {"build": "success", "activate": "success", "works": "success", "upgrade": "success"}
            layer = report.job_layers("linux", outcomes, Path(tmp))["5"]
        self.assertEqual(layer, {"status": "skipped", "reason": "上周的配置现在已经构建不出来"})


def make_bundle(path: Path, executable: str | None = "App", mode: int = 0o755) -> None:
    (path / "Contents" / "MacOS").mkdir(parents=True)
    info = {"CFBundleExecutable": executable} if executable else {}
    with (path / "Contents" / "Info.plist").open("wb") as f:
        plistlib.dump(info, f)
    if executable:
        exe = path / "Contents" / "MacOS" / executable
        exe.write_text("#!/bin/sh\n")
        exe.chmod(mode)


class SmokeTest(QuietTest):
    def test_config_loads(self) -> None:
        tools, apps = smoke.load_config(REPO / "ci" / "key-tools.toml")
        self.assertIn("npm", {t.bin for t in tools if t.via == "asdf"})
        self.assertIn("Google Chrome.app", {a.name for a in apps})

    def test_bad_system_name_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp, "tools.toml")
            config.write_text('[[tools]]\nbin = "git"\nsystems = ["darwin"]\n')
            with self.assertRaises(ValueError):
                smoke.load_config(config)

    def test_missing_zsh_fails_every_tool(self) -> None:
        tools = [smoke.Tool(bin="git", args=("--version",), systems=frozenset({"linux"}), via="profile")]
        report_ = smoke.Report()
        smoke.check_zsh(tools, "/nonexistent/zsh", Path("/tmp"), "u", report_)
        self.assertEqual(len(report_.failed), 1)
        self.assertIn("zsh", report_.failed[0][1])

    def test_bundle_problems(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            good, no_exe, not_x = Path(tmp, "Good.app"), Path(tmp, "NoExe.app"), Path(tmp, "NotX.app")
            make_bundle(good)
            make_bundle(no_exe, executable=None)
            make_bundle(not_x, mode=0o644)
            self.assertIsNone(smoke.bundle_problem(good))
            self.assertIn("CFBundleExecutable", smoke.bundle_problem(no_exe))
            self.assertIn("不可执行", smoke.bundle_problem(not_x))
            self.assertEqual(smoke.bundle_problem(Path(tmp, "Missing.app")), "不存在")

    def test_uncopied_app_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp, "home")
            make_bundle(home / ".nix-profile" / "Applications" / "Thing.app")
            report_ = smoke.Report()
            smoke.check_apps([], home, report=report_, system_apps=Path(tmp, "sys"))
            self.assertEqual(len(report_.failed), 1)
            self.assertIn("没有被复制", report_.failed[0][1])

    def test_profile_tool_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            bindir = home / ".nix-profile" / "bin"
            bindir.mkdir(parents=True)
            for name, body in (("good", "echo good 1.0"), ("bad", "echo broken >&2; exit 3")):
                exe = bindir / name
                exe.write_text(f"#!/bin/sh\n{body}\n")
                exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
            report_ = smoke.Report()
            tools = [
                smoke.Tool(bin=name, args=("--version",), systems=frozenset({"linux"}), via="profile")
                for name in ("good", "bad", "absent")
            ]
            smoke.check_profiles(tools, home, "u", report_)
            reasons = [r for _, r in report_.failed]
            self.assertEqual(len(report_.passed), 1)
            self.assertIn("退出码 3", reasons[0])
            self.assertIn("broken", reasons[0])
            self.assertIn("没有装上", reasons[1])

    @unittest.skipUnless(shutil.which("zsh"), "needs zsh")
    def test_zsh_requires_home_binaries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            bindir = home / "bin"
            bindir.mkdir()
            for name, body in (("mine", "echo 1.0"), ("crash", "exit 4")):
                exe = bindir / name
                exe.write_text(f"#!/bin/sh\n{body}\n")
                exe.chmod(0o755)
            # The managed .zshenv is what puts the profile on PATH.
            (home / ".zshenv").write_text(f'path=("{bindir}" $path)\n')
            tools = [
                smoke.Tool(bin=b, args=("--version",), systems=frozenset({"linux"}), via="profile")
                for b in ("mine", "crash", "sh", "nowhere")
            ]
            report_ = smoke.Report()
            smoke.check_zsh(tools, shutil.which("zsh"), home, os.environ.get("USER", "u"), report_)
            reasons = dict(report_.failed)
            self.assertEqual(len(report_.passed), 1)
            self.assertIn("退出码 4", reasons["crash（新开的 zsh 终端）"])
            self.assertIn("系统自带", reasons["sh（新开的 zsh 终端）"])
            self.assertIn("找不到命令", reasons["nowhere（新开的 zsh 终端）"])


class FreshHomeTest(unittest.TestCase):
    def test_mac_preserves_caller_config_and_sets_substituters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            uname = Path(tmp) / "uname"
            uname.write_text("#!/bin/sh\necho Darwin\n")
            uname.chmod(0o755)
            env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"], NIX_CONFIG="connect-timeout = 73")
            result = subprocess.check_output(
                ["bash", str(REPO / "ci/fresh-home.sh"), "run", "ci", tmp, "printenv", "NIX_CONFIG"],
                env=env,
                text=True,
            )
            self.assertTrue(result.startswith("connect-timeout = 73\nsubstituters = https://cache.nixos.org "))


class ShellVariableTest(unittest.TestCase):
    """macOS runs workflow steps with its bash 3.2, which reads the first byte
    of a Chinese character after `$name` as part of the name: `$short）`
    failed with "unbound variable" under `set -u`. Brace such variables."""

    def test_no_bare_variable_before_non_ascii(self) -> None:
        bare = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*(?=[^\x00-\x7f])")
        files = [
            REPO / ".github" / "workflows" / "ci.yml",
            REPO / ".github" / "actions" / "build-target" / "action.yml",
            *sorted((REPO / "ci").glob("*.sh")),
        ]
        found = [
            f"{path.relative_to(REPO)}:{number}: {line.strip()}"
            for path in files
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
            if bare.search(line)
        ]
        self.assertEqual(found, [], "write ${name} before a non-ASCII character")


class ChangedPathsTest(QuietTest):
    def test_docs_and_sedulic_settings_skip_ci(self) -> None:
        for paths in (
            ["README.md"],
            ["AGENTS.md", "CLAUDE.md"],
            ["docs/agents/domain.md", "docs/adr/001.md"],
            ["LICENSE", "logo.png"],
            ["./README.md"],
            [".sedulic/workflow.yaml"],
        ):
            with self.subTest(paths=paths):
                self.assertFalse(changed_paths.needs_ci(paths))

    def test_code_and_workflow_paths_trigger_ci(self) -> None:
        for paths in (
            [],
            ["flake.nix"],
            ["README.md", "apps/kitty/default.nix"],
            [".github/workflows/ci.yml"],
            [".github/workflows/agentic-wiki-writer.md"],
            ["apps/foo/README.md"],
            [".sedulic/workflow.yaml", "flake.nix"],
            ["apps/foo/.sedulic/workflow.yaml"],
        ):
            with self.subTest(paths=paths):
                self.assertTrue(changed_paths.needs_ci(paths))

    def test_cli_writes_output_and_summary_on_skip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gh_output = Path(tmp) / "output"
            gh_summary = Path(tmp) / "summary"
            env = {
                "GITHUB_OUTPUT": str(gh_output),
                "GITHUB_STEP_SUMMARY": str(gh_summary),
            }
            old_env = {k: os.environ.get(k) for k in env}
            try:
                os.environ.update(env)
                self.assertEqual(
                    changed_paths.main(["--output", "run_ci", "--summary", "README.md", "docs/agents/domain.md"]),
                    0,
                )
            finally:
                for k, v in old_env.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
            self.assertEqual(gh_output.read_text(encoding="utf-8"), "run_ci=false\n")
            summary = gh_summary.read_text(encoding="utf-8")
            self.assertIn("已跳过构建与测试", summary)
            self.assertIn("`README.md`", summary)

    def test_cli_skips_summary_when_ci_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gh_output = Path(tmp) / "output"
            gh_summary = Path(tmp) / "summary"
            env = {
                "GITHUB_OUTPUT": str(gh_output),
                "GITHUB_STEP_SUMMARY": str(gh_summary),
            }
            old_env = {k: os.environ.get(k) for k in env}
            try:
                os.environ.update(env)
                self.assertEqual(changed_paths.main(["--output", "run_ci", "--summary", "flake.nix"]), 0)
            finally:
                for k, v in old_env.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
            self.assertEqual(gh_output.read_text(encoding="utf-8"), "run_ci=true\n")
            self.assertFalse(gh_summary.exists())


if __name__ == "__main__":
    unittest.main()
