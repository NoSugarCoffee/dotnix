#!/usr/bin/env bash
# Run every linter, with the tools from this flake's nixpkgs. A failing linter
# does not stop the others; the exit status is 1 if any of them failed. Only
# checks, never changes a file.
#
# nixfmt, ruff and shellcheck see only files git tracks, so `git add` a new
# file first.
#
# Usage: bash scripts/lint.sh
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

# Re-run this script with the linters on PATH.
if [ "${1:-}" != --in-nix-shell ]; then
  exec nix shell --inputs-from . \
    nixpkgs#statix nixpkgs#deadnix nixpkgs#nixfmt \
    nixpkgs#ruff nixpkgs#shellcheck \
    --command bash scripts/lint.sh --in-nix-shell
fi

# Otherwise ruff writes .ruff_cache/ into the repo.
export RUFF_NO_CACHE=true

status=0

# run <title> <command...>
run() {
  local title=$1
  shift
  echo "::group::$title"
  # The || keeps one failure from aborting the rest under `set -e`.
  "$@" || status=1
  echo "::endgroup::"
}

# on_tracked <pattern...> -- <command...>
# Run the command on the tracked files matching the patterns. Without files a
# linter would pass, wait for input or pick its own, so that is a failure.
# shellcheck disable=SC2329 # Invoked through run.
on_tracked() {
  local patterns=() files=() list file
  while [ "$1" != -- ]; do
    patterns+=("$1")
    shift
  done
  shift
  if ! list=$(git ls-files -- "${patterns[@]}"); then
    echo "lint: git ls-files failed for ${patterns[*]}; $1 did not run" >&2
    return 1
  fi
  if [ -z "$list" ]; then
    echo "lint: no tracked files match ${patterns[*]}; $1 did not run" >&2
    return 1
  fi
  while IFS= read -r file; do
    files+=("$file")
  done <<<"$list"
  "$@" "${files[@]}"
}

run statix statix check .
run deadnix deadnix --fail .
run nixfmt on_tracked "*.nix" -- nixfmt --check
run ruff on_tracked "*.py" -- ruff check
run shellcheck on_tracked \
  "scripts/*.sh" "ci/*.sh" ".github/workflows/scripts/*.sh" -- shellcheck

exit "$status"
