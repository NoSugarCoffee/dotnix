"""Shared Go build cache for parallel checkouts. All sizes are decimal bytes."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import time
from typing import NamedTuple


HOME = Path.home()
CACHE = HOME / ("Library/Caches" if sys.platform == "darwin" else ".cache") / "dotnix-go-build"
STATE = HOME / ".local/state/dotnix-go"
GB = 10**9
HIGH, LOW, RESERVE = 50 * GB, 30 * GB, 80 * GB
ENTRY = re.compile(r"[0-9a-f]{64}-[ad]")


def start_go(wrapper, args):
    for folder in os.get_exec_path():
        candidate = Path(folder) / "go"
        if candidate.is_file() and os.access(candidate, os.X_OK) and not candidate.samefile(wrapper):
            break
    else:
        sys.exit("No Go toolchain after the dotnix wrapper on PATH")

    flags = os.environ.get("GOFLAGS", "")
    if not re.search(r"(?:^|\s)--?trimpath(?:=|\s|$)", flags):
        os.environ["GOFLAGS"] = (flags + " -trimpath").strip()
    if not os.environ.get("GOCACHE"):
        os.environ["GOCACHE"] = str(CACHE)
    if same_cache(os.environ["GOCACHE"]):
        # exec preserves this shared lock for the lifetime of the Go command.
        lock = open_lock()
        fcntl.flock(lock, fcntl.LOCK_SH)
        os.set_inheritable(lock.fileno(), True)
    os.execv(candidate, [str(candidate), *args])


def same_cache(path):
    # Go requires an absolute GOCACHE; ~ and relative values disable the cache.
    candidate = Path(path)
    if not candidate.is_absolute():
        return False
    try:
        return candidate.resolve() == CACHE.resolve()
    except OSError:
        return False


def open_lock():
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    return (STATE / "build.lock").open("a")


class Entry(NamedTuple):
    stamp: int
    path: Path
    inode: int
    size: int
    binary: str = ""


def inspect(path):
    info = path.lstat()
    if stat.S_ISREG(info.st_mode):
        return Entry(info.st_mtime_ns, path, info.st_ino, info.st_blocks * 512)
    # Go can store a single executable inside a hash-named data directory.
    if stat.S_ISDIR(info.st_mode) and path.name.endswith("-d"):
        children = list(path.iterdir())
        if len(children) == 1:
            child = children[0].lstat()
            if stat.S_ISREG(child.st_mode) and child.st_mode & 0o111:
                size = (info.st_blocks + child.st_blocks) * 512
                return Entry(info.st_mtime_ns, path, child.st_ino, size, children[0].name)


def entries(root):
    for i in range(256):
        bucket = root / f"{i:02x}"
        if bucket.is_symlink() or not bucket.is_dir():
            continue
        for path in bucket.iterdir():
            if path.name.startswith(bucket.name) and ENTRY.fullmatch(path.name):
                try:
                    entry = inspect(path)
                except FileNotFoundError:
                    continue
                if entry:
                    yield entry


def trim(root, free, apply):
    rows = list(entries(root))
    total = sum(e.size for e in rows)
    needed = total >= HIGH or (free < RESERVE and total > 0)
    target = max(0, min(LOW, total - max(0, RESERVE - free))) if needed else total
    result = dict(
        bytes_before=total,
        free_before=free,
        trigger=needed,
        target=target,
        bytes_removed=0,
        status="pending" if needed else "idle",
    )
    if not (apply and needed):
        return result
    for entry in sorted(rows):
        if total - result["bytes_removed"] <= target:
            break
        path = entry.path
        try:
            if path.parent.is_symlink() or inspect(path) != entry:
                continue
            if entry.binary:
                (path / entry.binary).unlink()
                path.rmdir()
            else:
                path.unlink()
            result["bytes_removed"] += entry.size
        except FileNotFoundError:
            continue
    result["status"] = "trimmed" if total - result["bytes_removed"] <= target else "partial"
    return result


def check(apply):
    with open_lock() as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return dict(status="deferred_busy", trigger=False)
        if CACHE.resolve() != CACHE:
            sys.exit("Refusing redirected Go cache")
        if not CACHE.exists():
            return dict(status="idle", trigger=False, bytes_before=0)
        if not CACHE.is_dir() or CACHE.stat().st_uid != os.getuid():
            sys.exit("Unexpected Go cache owner or type")
        return trim(CACHE, shutil.disk_usage(CACHE).free, apply)


def main():
    if sys.argv[1:2] == ["--go"]:
        start_go(sys.argv[2], sys.argv[3:])
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("--needed", "--apply", "--report"):
        modes.add_argument(mode, action="store_true")
    args = parser.parse_args()
    result = check(args.apply)
    result["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
    msg = json.dumps(result)
    print(msg)
    if not args.report:
        (STATE / ("last-run.json" if args.apply else "last-check.json")).write_text(msg + "\n")
    return int(args.needed and not result["trigger"])


if __name__ == "__main__":
    sys.exit(main())
