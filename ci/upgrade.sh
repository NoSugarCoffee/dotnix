#!/usr/bin/env bash
# Layer 5, weekly: a machine that switched to last week's main must upgrade
# cleanly to this one. Empties the home, activates the configuration main had
# seven days ago, then activates this run's build on top of it, and runs the
# same checks as a fresh install on the result.
#
#   upgrade.sh <user> <home> <attribute> <new activation package> <reasons dir>
#
# Only the new activation's output is scanned: last week's warnings were last
# week's to fix. If last week's configuration no longer builds because a
# vendor pulled a download, there is nothing to upgrade from; that is written
# to <reasons dir>/upgrade.skipped.txt and the step passes.
set -euo pipefail

user=$1
home=$2
attribute=$3
new=$4
reasons=$5
here=$(cd "$(dirname "$0")" && pwd)

old_rev=$(git log -1 --before='7 days ago' --format=%H HEAD)
if [[ -z $old_rev ]]; then
  echo "main 上没有一周前的提交，这次没法测升级" > "$reasons/upgrade.skipped.txt"
  exit 0
fi
short=${old_rev:0:7}
echo "upgrading from $old_rev"

# A failed build is retried once, so a network blip does not pass for "can't
# build". Only a download the vendor no longer serves (404, or a different
# file under the same URL) means there is nothing to upgrade from; any other
# failure is reported.
old_link=$(mktemp -d)/old
build_log=$(mktemp)
built=0
for _ in 1 2; do
  if nix build --out-link "$old_link" "git+file://$PWD?rev=$old_rev#$attribute" 2>&1 | tee "$build_log"; then
    built=1
    break
  fi
done
if [[ $built -eq 0 ]]; then
  if grep -qE 'HTTP error 404|hash mismatch in fixed-output derivation' "$build_log"; then
    echo "上周的配置（${short}）用到的下载文件已被厂商删除或替换，这次没法测升级" > "$reasons/upgrade.skipped.txt"
    exit 0
  fi
  echo "上周的配置（${short}）构建失败：$(python3 "$here/report.py" build-reason "$build_log")" > "$reasons/upgrade.txt"
  exit 1
fi

"$here/fresh-home.sh" reset "$user" "$home"

echo "::group::activate last week's configuration ($short)"
if ! "$here/fresh-home.sh" run "$user" "$home" "$(readlink -f "$old_link")/activate"; then
  echo "::endgroup::"
  echo "上周的配置（${short}）在空白用户目录里就装不上，没法在它上面测升级" > "$reasons/upgrade.txt"
  exit 1
fi
echo "::endgroup::"

log=$(mktemp)
status=0
"$here/fresh-home.sh" run "$user" "$home" "$new/activate" 2>&1 | tee "$log" || status=$?
if [[ $status -ne 0 ]]; then
  last=$(grep -v '^[[:space:]]*$' "$log" | tail -n 1 | cut -c1-200 || true)
  echo "从上周的配置（${short}）升级时安装脚本出错退出（退出码 ${status}）：\`$last\`" > "$reasons/upgrade.txt"
  exit 1
fi
if ! python3 "$here/activation_log.py" "$log" --allowlist "$here/activation-allowlist.txt" \
  --reason "$reasons/upgrade-activation.txt"; then
  echo "从上周的配置（${short}）升级时：$(cat "$reasons/upgrade-activation.txt")" > "$reasons/upgrade.txt"
  exit 1
fi

checks=$(mktemp -d /tmp/dotnix-ci.XXXXXX)
cp -R "$here" "$checks/"
chmod -R a+rX "$checks"
system=$([[ $(uname -s) == Darwin ]] && echo macos || echo linux)
if ! "$here/fresh-home.sh" run "$user" "$home" python3 "$checks/ci/smoke.py" \
  --system "$system" --home "$home" --user "$user" --reason "$reasons/upgrade-works.txt"; then
  echo "从上周的配置（${short}）升级后：$(cat "$reasons/upgrade-works.txt")" > "$reasons/upgrade.txt"
  exit 1
fi
