"""Fail CI when activating the configuration printed an error.

Activation steps that can fail on a laptop without breaking the switch (asdf
downloads, `pi install`, app copies) catch their own failure and print a
`warning:` line, so the activation script still exits 0. On a fresh CI home
none of them should fail, so this scans the captured output for those lines
and for the usual signs of a command that could not run. A line that is
expected in CI and harmless (the runner has no login keychain) is listed in
ci/activation-allowlist.txt with the reason.

Usage: activation_log.py LOG [--allowlist FILE] [--reason FILE]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Matched against each line after stripping terminal colour codes.
FAILURE_PATTERNS = [
    re.compile(p)
    for p in (
        r"^warning:",
        r"^error:",
        r"^Error:",
        r"^fatal:",
        r"command not found",
        r"Executable not found",
        r"No such file or directory",
        r"Permission denied",
        r"Traceback \(most recent call last\)",
    )
]
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def load_allowlist(path: Path | None) -> list[re.Pattern[str]]:
    """One regex per line; the `#` comment lines above each say why."""
    if path is None:
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [re.compile(line) for line in lines if line.strip() and not line.startswith("#")]


def find_failures(lines: list[str], allowlist: list[re.Pattern[str]]) -> list[str]:
    failures = []
    for raw in lines:
        line = ANSI.sub("", raw).rstrip()
        if not any(p.search(line) for p in FAILURE_PATTERNS):
            continue
        if any(p.search(line) for p in allowlist):
            continue
        failures.append(line)
    return failures


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log", type=Path)
    parser.add_argument("--allowlist", type=Path)
    parser.add_argument("--reason", type=Path, help="write a one-line Chinese reason here on failure")
    args = parser.parse_args(argv)

    lines = args.log.read_text(encoding="utf-8", errors="replace").splitlines()
    failures = find_failures(lines, load_allowlist(args.allowlist))
    if not failures:
        print(f"activation output: no errors in {len(lines)} lines")
        return 0
    for line in failures:
        print(f"::error title=安装步骤报错::{line}")
    if args.reason:
        more = f"（另有 {len(failures) - 1} 处）" if len(failures) > 1 else ""
        args.reason.write_text(f"安装过程中有步骤报错：`{failures[0]}`{more}\n", encoding="utf-8")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
