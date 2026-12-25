"""Decide whether a PR's changed files need heavy CI (lint + Linux/macOS builds).

Changes to only docs (root *.md, docs/**, LICENSE, logo.png) or Sedulic's
settings (.sedulic/**), which no build or test reads, skip Nix builds and tests
while keeping required status checks green via job-level conditionals.
Markdown files under .github/workflows/ are tested by unit tests, and files
under apps/ can be linked into $HOME, so both still trigger CI.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Iterable

DOC_FILES = frozenset({"LICENSE", "logo.png"})


def is_unbuilt_path(path: str) -> bool:
    normalized = path.strip().lstrip("/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    if not normalized:
        return False
    if normalized in DOC_FILES:
        return True
    if normalized.startswith(("docs/", ".sedulic/")):
        return True
    return "/" not in normalized and normalized.endswith(".md")


def needs_ci(paths: Iterable[str]) -> bool:
    cleaned = [line.strip() for line in paths if line.strip()]
    if not cleaned:
        # Fail safe: if we cannot determine what changed, run full CI.
        return True
    return any(not is_unbuilt_path(path) for path in cleaned)


def render_skip_summary(paths: list[str]) -> str:
    listed = "、".join(f"`{path}`" for path in paths)
    return (
        "## 这次检查的结果\n\n"
        "⏭ 本次只改了文档或 Sedulic 设置，已跳过构建与测试。\n\n"
        f"变更文件：{listed}\n"
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", help="GITHUB_OUTPUT key to write ('true' or 'false')")
    parser.add_argument("--summary", action="store_true", help="write skip notice to GITHUB_STEP_SUMMARY")
    parser.add_argument("files", nargs="*", help="changed file paths (reads stdin when omitted)")
    args = parser.parse_args(argv)

    raw_paths = args.files if args.files else sys.stdin.read().splitlines()
    paths = [line.strip() for line in raw_paths if line.strip()]
    run_ci = needs_ci(paths)
    value = "true" if run_ci else "false"

    if run_ci:
        print(f"run_ci=true ({len(paths)} changed file(s))")
    else:
        print(f"run_ci=false (nothing to build: {', '.join(paths)})")

    if args.output:
        target = os.environ.get("GITHUB_OUTPUT")
        if target:
            with open(target, "a", encoding="utf-8") as f:
                f.write(f"{args.output}={value}\n")

    if not run_ci and args.summary:
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            with open(summary_path, "a", encoding="utf-8") as f:
                f.write(render_skip_summary(paths))

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
