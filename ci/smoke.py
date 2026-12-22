"""Prove the activated configuration works: the key tools run and apps are whole.

Each tool in ci/key-tools.toml is run twice: straight from the activated
profile (or asdf's shims), and inside an interactive zsh started with an
empty environment, the way a new terminal starts. The zsh run must resolve the
command to something under $HOME: the runner image ships its own git, node,
go and java, and finding those would hide broken PATH wiring.

On macOS every app the profile ships must also have been copied out as a
complete bundle, plus the apps the list names.

Usage: smoke.py --system macos|linux --home DIR --user NAME
                [--config ci/key-tools.toml] [--reason FILE]
"""

from __future__ import annotations

import argparse
import os
import plistlib
import shlex
import subprocess
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL_TIMEOUT_S = 60
# Inside zsh a hung tool is stopped by perl's alarm (perl ships with macOS
# and Ubuntu); SIGALRM's exit status is 128 + 14.
ALARM_EXIT = "142"
ZSH_TIMEOUT_S = 900
USER_APPS = "Applications/Home Manager Apps"
SYSTEM_APPS = Path("/Applications")
COPY_SENTINEL_ATTR = "home-manager.copied"


@dataclass(frozen=True)
class Tool:
    bin: str
    args: tuple[str, ...]
    systems: frozenset[str]
    via: str


@dataclass(frozen=True)
class App:
    name: str
    folder: str


@dataclass
class Report:
    passed: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)

    def ok(self, what: str) -> None:
        self.passed.append(what)
        print(f"ok    {what}")

    def fail(self, what: str, reason: str) -> None:
        self.failed.append((what, reason))
        print(f"::error title={what}::{reason}")


def load_config(path: Path) -> tuple[list[Tool], list[App]]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    tools = [
        Tool(
            bin=t["bin"],
            args=tuple(t.get("args", ["--version"])),
            systems=frozenset(t.get("systems", ["macos", "linux"])),
            via=t.get("via", "profile"),
        )
        for t in data.get("tools", [])
    ]
    apps = [App(name=a["name"], folder=a["folder"]) for a in data.get("apps", [])]
    for tool in tools:
        if tool.via not in ("profile", "asdf"):
            raise ValueError(f"{path}: tool {tool.bin}: via must be profile or asdf, not {tool.via!r}")
        if not tool.systems <= {"macos", "linux"}:
            raise ValueError(f"{path}: tool {tool.bin}: systems must be macos and/or linux, not {sorted(tool.systems)}")
    for app in apps:
        if app.folder not in ("user", "system"):
            raise ValueError(f"{path}: app {app.name}: folder must be user or system, not {app.folder!r}")
    return tools, apps


def clean_env(home: Path, user: str, path: str) -> dict[str, str]:
    return {"HOME": str(home), "USER": user, "LOGNAME": user, "PATH": path, "TERM": "dumb", "LANG": "C.UTF-8"}


def first_line(text: str) -> str:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return lines[0][:200] if lines else ""


def tool_path(home: Path, tool: Tool) -> Path:
    if tool.via == "asdf":
        return home / ".asdf" / "shims" / tool.bin
    return home / ".nix-profile" / "bin" / tool.bin


def profile_result(tool: Tool, home: Path, user: str) -> tuple[bool, str]:
    exe = tool_path(home, tool)
    if not exe.exists():
        return False, f"关键工具 {tool.bin} 没有装上：找不到 {exe}"
    path = f"{home}/.nix-profile/bin:{home}/.asdf/shims:/usr/bin:/bin"
    try:
        result = subprocess.run(
            [str(exe), *tool.args],
            env=clean_env(home, user, path),
            cwd=home,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=TOOL_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return False, f"关键工具 {tool.bin} 运行超过 {TOOL_TIMEOUT_S} 秒没有结束"
    except OSError as exc:
        return False, f"关键工具 {tool.bin} 无法启动：{exc}"
    if result.returncode != 0:
        output = first_line(result.stderr) or first_line(result.stdout)
        return False, f"关键工具 {tool.bin} 无法运行（退出码 {result.returncode}）：{output}"
    return True, first_line(result.stdout) or first_line(result.stderr)


def check_profiles(tools: list[Tool], home: Path, user: str, report: Report) -> None:
    # Launch independent binaries together, reporting in config order so
    # the first failure in the summary does not depend on process timing.
    with ThreadPoolExecutor(max_workers=4) as pool:
        checks = [pool.submit(profile_result, tool, home, user) for tool in tools]
        for tool, check in zip(tools, checks, strict=True):
            what = f"{tool.bin}（直接运行）"
            success, detail = check.result()
            if success:
                report.ok(f"{what}: {detail}")
            else:
                report.fail(what, detail)


def zsh_script(tools: list[Tool]) -> str:
    """One interactive zsh for every tool; each prints a parseable result line."""
    lines = []
    for tool in tools:
        cmd = shlex.join(["perl", "-e", "alarm shift; exec @ARGV or die", str(TOOL_TIMEOUT_S), tool.bin, *tool.args])
        name = shlex.quote(tool.bin)
        lines.append(
            f"p=$(whence -p {name}); "
            f'if [[ -z $p ]]; then print -r -- "@@smoke {tool.bin} missing"; '
            f'else out=$({cmd} 2>&1 </dev/null); rc=$?; print -r -- "@@smoke {tool.bin} $rc $p"; '
            f'if [[ $rc != 0 ]]; then lines=("${{(@f)out}}"); print -r -- "@@out {tool.bin} $lines[1]"; fi; fi'
        )
    return "\n".join(lines) + "\n"


def parse_zsh_output(output: str) -> tuple[dict[str, tuple[str, str]], dict[str, str]]:
    results: dict[str, tuple[str, str]] = {}
    messages: dict[str, str] = {}
    for line in output.splitlines():
        if line.startswith("@@smoke "):
            parts = line.split(" ", 3)
            results[parts[1]] = (parts[2], parts[3] if len(parts) > 3 else "")
        elif line.startswith("@@out "):
            parts = line.split(" ", 2)
            messages[parts[1]] = parts[2] if len(parts) > 2 else ""
    return results, messages


def check_zsh(tools: list[Tool], zsh: str, home: Path, user: str, report: Report) -> None:
    try:
        result = subprocess.run(
            [zsh, "-i", "-c", zsh_script(tools)],
            env=clean_env(home, user, "/usr/bin:/bin"),
            cwd=home,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=ZSH_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        report.fail("zsh", f"在 zsh 里检查关键工具超过 {ZSH_TIMEOUT_S} 秒没有结束")
        return
    except OSError as exc:
        report.fail("zsh", f"zsh 无法启动（{zsh}）：{exc}")
        return
    results, messages = parse_zsh_output(result.stdout)
    for tool in tools:
        what = f"{tool.bin}（新开的 zsh 终端）"
        if tool.bin not in results:
            report.fail(what, f"zsh 启动失败，没能检查 {tool.bin}：{first_line(result.stderr)}")
            continue
        rc, found = results[tool.bin]
        if rc == "missing":
            report.fail(what, f"新开的终端里找不到命令 {tool.bin}（PATH 没配好）")
        elif not found.startswith(f"{home}/"):
            report.fail(what, f"新开的终端里 {tool.bin} 用的是系统自带的 {found}，不是这套配置装的")
        elif rc == ALARM_EXIT:
            report.fail(what, f"新开的终端里 {tool.bin} 运行超过 {TOOL_TIMEOUT_S} 秒没有结束")
        elif rc != "0":
            report.fail(what, f"新开的终端里 {tool.bin} 无法运行（退出码 {rc}）：{messages.get(tool.bin, '')}")
        else:
            report.ok(f"{what}: {found}")


def bundle_problem(bundle: Path) -> str | None:
    """Why a .app is not a complete bundle, or None when it is."""
    if not bundle.is_dir():
        return "不存在"
    info = bundle / "Contents" / "Info.plist"
    if not info.is_file():
        return "缺少 Contents/Info.plist"
    try:
        with info.open("rb") as f:
            plist = plistlib.load(f)
    except (plistlib.InvalidFileException, ValueError) as exc:
        return f"Info.plist 无法读取（{exc}）"
    executable = plist.get("CFBundleExecutable")
    if not executable:
        return "Info.plist 没写主程序（CFBundleExecutable）"
    exe = bundle / "Contents" / "MacOS" / executable
    if not exe.is_file():
        return f"缺少主程序 Contents/MacOS/{executable}"
    if not os.access(exe, os.X_OK):
        return f"主程序 Contents/MacOS/{executable} 不可执行"
    return None


def has_copy_sentinel(bundle: Path) -> bool:
    if not bundle.is_dir() or not Path("/usr/bin/xattr").exists():
        return False
    result = subprocess.run(
        ["/usr/bin/xattr", "-p", COPY_SENTINEL_ATTR, str(bundle)], capture_output=True, check=False
    )
    return result.returncode == 0


def check_apps(apps: list[App], home: Path, report: Report, system_apps: Path) -> None:
    user_apps = home / USER_APPS
    for app in apps:
        bundle = (user_apps if app.folder == "user" else system_apps) / app.name
        what = f"应用 {app.name}"
        problem = bundle_problem(bundle)
        if problem:
            report.fail(what, f"应用 {app.name} 不完整：{problem}（{bundle}）")
        elif app.folder == "system" and not has_copy_sentinel(bundle):
            report.fail(what, f"应用 {app.name} 在 /Applications 里，但没有本配置的归属标记 {COPY_SENTINEL_ATTR}")
        else:
            report.ok(f"{what}: {bundle}")

    # Every bundle the profile ships, whether or not the list names it.
    shipped = home / ".nix-profile" / "Applications"
    for source in sorted(shipped.glob("*.app")) if shipped.is_dir() else []:
        system_copy = system_apps / source.name
        # Only a copy this configuration stamped counts in /Applications; a
        # preinstalled app of the same name would hide a missing copy.
        copies = [user_apps / source.name] + ([system_copy] if has_copy_sentinel(system_copy) else [])
        copy = next((c for c in copies if c.is_dir()), None)
        what = f"应用 {source.name}（复制）"
        if copy is None:
            report.fail(what, f"应用 {source.name} 没有被复制到 {user_apps} 或 /Applications")
            continue
        problem = bundle_problem(copy)
        if problem:
            report.fail(what, f"应用 {source.name} 复制后不完整：{problem}（{copy}）")
        else:
            report.ok(f"{what}: {copy}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--system", choices=["macos", "linux"], required=True)
    parser.add_argument("--home", type=Path, required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--config", type=Path, default=REPO / "ci" / "key-tools.toml")
    parser.add_argument("--reason", type=Path, help="write a one-line Chinese reason here on failure")
    parser.add_argument("--zsh", help="zsh to start (default: /bin/zsh on macOS, the profile's on Linux)")
    args = parser.parse_args(argv)

    tools, apps = load_config(args.config)
    tools = [t for t in tools if args.system in t.systems]
    report = Report()

    print("::group::关键工具（直接运行）")
    check_profiles(tools, args.home, args.user, report)
    print("::endgroup::")

    print("::group::关键工具（新开的 zsh 终端）")
    zsh = args.zsh or ("/bin/zsh" if args.system == "macos" else str(args.home / ".nix-profile" / "bin" / "zsh"))
    check_zsh(tools, zsh, args.home, args.user, report)
    print("::endgroup::")

    if args.system == "macos":
        print("::group::应用")
        check_apps(apps, args.home, report, SYSTEM_APPS)
        print("::endgroup::")

    print(f"{len(report.passed)} passed, {len(report.failed)} failed")
    if not report.failed:
        return 0
    if args.reason:
        more = f"（另有 {len(report.failed) - 1} 项）" if len(report.failed) > 1 else ""
        args.reason.write_text(f"{report.failed[0][1]}{more}\n", encoding="utf-8")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
