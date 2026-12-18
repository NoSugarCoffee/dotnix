"""Turn CI step results into a plain-Chinese table on the run's summary page.

The owner reads this table, not the logs, so it says per layer whether the
configuration passed and, on failure, one line on why, without Nix terms.

  report.py build-reason LOG             reason for a failed build, from its log
  report.py layers --job JOB ...         a job's layer results, as a job output
  report.py table                        the summary table, from the jobs' outputs
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

LAYERS = {
    "1": ("配置", "设置文件没有写错：单元测试、格式检查通过，四套系统的配置都能生成"),
    "2": ("软件包", "所有软件都能下载或编译出来"),
    "3": ("安装", "在空白的用户目录里从零安装，过程中没有任何报错"),
    "4": ("可用", "关键命令能运行、新开的终端能找到它们，应用完整"),
    "5": ("升级", "从上一版配置升级到这一版也能装好（只在每周检查里跑）"),
}
STATUS = {
    "success": "✅ 通过",
    "failure": "❌ 失败",
    "cancelled": "⚪ 已取消",
    "skipped": "⏭ 未运行",
    "": "⏭ 未运行",
}
SYSTEM_NAMES = {"macos": "macOS", "linux": "Linux"}

# The lint job's steps, in order, with what a failure of each means.
LINT_STEPS = {
    "test": "单元测试没有通过",
    "lint": "代码格式或写法检查没有通过",
    "flakecheck": "配置的整体结构检查没有通过",
    "eval": "某个系统的配置生成不出来（设置写错了或引用了不存在的东西）",
    "bootstrap": "新机器一键安装脚本改写账号后，配置无法使用",
}
# The steps of a build job that make up each layer.
BUILD_STEPS = {"2": ("newbuilds", "build"), "3": ("activate",), "4": ("works",), "5": ("upgrade",)}
# Layers only the weekly run has.
WEEKLY_LAYERS = {"5"}
NEWBUILDS_REASON = "检查这次依赖更新会不会让软件需要在本机编译时出错，详见日志"

DRV_NAME = r"/nix/store/[a-z0-9]{32}-([^'\"]+?)\.drv"
BUILD_REASONS = [
    (re.compile(r"The option [`‘']([^'’]+)['’] does not exist"), "配置里用了不存在的设置项 {0}"),
    (re.compile(r"hash mismatch in fixed-output derivation '" + DRV_NAME), "软件包 {0} 下载到的文件和记录的不一致（上游换了文件）"),
    (re.compile(r"unable to download '([^']+)': HTTP error (\d+)"), "下载失败：{0} 返回 HTTP {1}"),
    (re.compile(r"builder for '" + DRV_NAME + r"' failed"), "软件包 {0} 下载或编译失败"),
    (re.compile(r"Cannot build '" + DRV_NAME), "软件包 {0} 下载或编译失败"),
]


def build_reason(log: str) -> str:
    for pattern, template in BUILD_REASONS:
        match = pattern.search(log)
        if match:
            return template.format(*match.groups())
    errors = [line.strip() for line in log.splitlines() if line.lstrip().startswith("error:")]
    if errors:
        return f"构建出错：`{errors[0][:200]}`"
    return "构建失败，日志里没有找到具体原因"


def read_reason(reasons_dir: Path, name: str) -> str:
    path = reasons_dir / f"{name}.txt"
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def job_layers(job: str, outcomes: dict[str, str], reasons_dir: Path) -> dict[str, dict[str, str]]:
    if job == "lint":
        failed = [step for step in LINT_STEPS if outcomes.get(step) == "failure"]
        if failed:
            reasons = []
            for step in failed:
                detail = read_reason(reasons_dir, step)
                reasons.append(f"{LINT_STEPS[step]}：{detail}" if detail else LINT_STEPS[step])
            return {"1": {"status": "failure", "reason": "；".join(reasons)}}
        statuses = {outcomes.get(step, "") for step in LINT_STEPS}
        status = "success" if statuses == {"success"} else ("cancelled" if "cancelled" in statuses else "skipped")
        return {"1": {"status": status, "reason": ""}}

    layers = {}
    blocked = False
    for layer, steps in BUILD_STEPS.items():
        statuses = [outcomes.get(step, "") for step in steps]
        reasons = []
        for step, step_status in zip(steps, statuses):
            if step_status == "failure":
                fallback = NEWBUILDS_REASON if step == "newbuilds" else f"第 {layer} 层检查失败，详见日志"
                reasons.append(read_reason(reasons_dir, step) or fallback)
        if reasons:
            status = "failure"
        elif "cancelled" in statuses:
            status = "cancelled"
        elif "success" in statuses:
            status = "success"
        else:
            status = "skipped"
        skipped_note = read_reason(reasons_dir, f"{steps[0]}.skipped") if status == "success" else ""
        if skipped_note:
            status = "skipped"
            reasons.append(skipped_note)
        if status == "skipped" and blocked:
            reasons.append("上一层失败，没有运行")
        blocked = blocked or status in ("failure", "cancelled")
        layers[layer] = {"status": status, "reason": "；".join(reasons)}
    return layers


def render_table(lint: dict, systems: dict[str, dict], full_build: bool, weekly: bool) -> str:
    rows = []
    failed_layers = []
    lint_layer = lint.get("1", {"status": "", "reason": ""})
    rows.append(("1", STATUS.get(lint_layer["status"], lint_layer["status"]), lint_layer["reason"]))
    if lint_layer["status"] == "failure":
        failed_layers.append("1")
    layers = set(BUILD_STEPS) if weekly else set(BUILD_STEPS) - WEEKLY_LAYERS
    for layer in sorted(layers):
        results, reasons = [], []
        for system, layers in systems.items():
            entry = layers.get(layer, {"status": "", "reason": ""})
            results.append(f"{SYSTEM_NAMES[system]} {STATUS.get(entry['status'], entry['status'])}")
            if entry["reason"]:
                reasons.append(f"{SYSTEM_NAMES[system]}：{entry['reason']}")
            if entry["status"] == "failure" and layer not in failed_layers:
                failed_layers.append(layer)
        rows.append((layer, " · ".join(results), "<br>".join(reasons)))

    kind = (
        "完整版（所有软件都真实下载）"
        if full_build
        else "PR 快速版（IntelliJ、Chrome、Cursor 等大型软件用替身代替，不下载）"
    )
    statuses = [lint_layer["status"]] + [
        systems[system].get(layer, {"status": ""})["status"] for system in systems for layer, _, _ in rows[1:]
    ]
    if failed_layers:
        first = failed_layers[0]
        verdict = f"❌ 第 {first} 层（{LAYERS[first][0]}）出了问题，原因见下表。"
    elif all(status == "success" for status in statuses):
        verdict = "✅ 这套配置能在一台新机器上装好并正常使用。"
    else:
        verdict = "⚪ 有检查被取消或没有运行，这次的结果不能说明配置是好是坏。"
    out = ["## 这次检查的结果", "", verdict, "", f"检查的是：{kind}", ""]
    out += ["| 层 | 检查什么 | 结果 | 失败原因 |", "|---|---|---|---|"]
    for layer, result, reason in rows:
        name, desc = LAYERS[layer]
        out.append(f"| {layer} {name} | {desc} | {result} | {escape(reason)} |")
    return "\n".join(out) + "\n"


def escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_reason = sub.add_parser("build-reason")
    p_reason.add_argument("log", type=Path)

    p_layers = sub.add_parser("layers")
    p_layers.add_argument("--job", choices=["lint", "macos", "linux"], required=True)
    p_layers.add_argument("--outcome", action="append", default=[], metavar="STEP=OUTCOME")
    p_layers.add_argument("--reasons", type=Path, required=True)
    p_layers.add_argument("--output", required=True, help="name of the step output to set")

    sub.add_parser("table", help="reads LINT, MACOS, LINUX, HOME_CONFIGURATIONS and WEEKLY_RUN from the environment")

    args = parser.parse_args(argv)
    if args.command == "build-reason":
        print(build_reason(args.log.read_text(encoding="utf-8", errors="replace")))
    elif args.command == "layers":
        outcomes = dict(item.split("=", 1) for item in args.outcome)
        layers = json.dumps(job_layers(args.job, outcomes, args.reasons), ensure_ascii=False)
        print(layers)
        target = os.environ.get("GITHUB_OUTPUT")
        if target:
            with open(target, "a", encoding="utf-8") as f:
                f.write(f"{args.output}={layers}\n")
    else:
        def load(name: str) -> dict:
            raw = os.environ.get(name, "")
            return json.loads(raw) if raw else {}

        lint = load("LINT")
        systems = {system: load(system.upper()) for system in ("macos", "linux")}
        table = render_table(
            lint,
            systems,
            full_build=os.environ.get("HOME_CONFIGURATIONS") == "homeConfigurations",
            weekly=os.environ.get("WEEKLY_RUN") == "true",
        )
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write(table)
        print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
