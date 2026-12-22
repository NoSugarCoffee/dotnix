#!/usr/bin/env bash
# The empty home CI installs the configuration into, at the path the
# configuration names (/Users/<user> or /home/<user>).
#
#   fresh-home.sh create <user> <home>    make the home (and, on Linux, the account)
#   fresh-home.sh reset <user> <home>     empty the home again
#   fresh-home.sh run <user> <home> CMD…  run CMD as that user in that home
#
# On Linux the account is real and lingering, so it has its own systemd user
# manager: activation starts the configuration's user units (nix-gc.timer)
# there, as on a new machine. Borrowing the runner's account instead points
# systemctl at the runner's manager, which cannot see units linked into
# another home. On macOS the runner's account is reused with HOME and USER
# pointed at the new home: launchd agents load into the runner's GUI domain,
# and copyApps needs the runner's write access to /Applications.
set -euo pipefail

command=$1
user=$2
home=$3
shift 3

case "$(uname -s)-$command" in
  Linux-create)
    # No --create-home: the runner image's /etc/skel is full of preinstalled
    # toolchains (.cargo, .dotnet, ...), and a new machine's home is empty.
    sudo useradd --no-create-home --home-dir "$home" --shell /bin/bash "$user"
    sudo mkdir -p "$home"
    sudo chown "$user:" "$home"
    sudo loginctl enable-linger "$user"
    uid=$(id -u "$user")
    for _ in $(seq 60); do
      sudo test -S "/run/user/$uid/bus" && exit 0
      sleep 1
    done
    echo "systemd user manager for $user did not start" >&2
    systemctl status "user@$uid.service" --no-pager >&2 || true
    sudo ls -la "/run/user/$uid" >&2 || true
    exit 1
    ;;
  Linux-run)
    uid=$(id -u "$user")
    exec sudo -u "$user" -H env \
      HOME="$home" USER="$user" LOGNAME="$user" \
      GITHUB_ACTIONS="${GITHUB_ACTIONS:-}" \
      XDG_RUNTIME_DIR="/run/user/$uid" \
      DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
      PATH="$PATH" "$@"
    ;;
  Linux-reset)
    sudo find "$home" -mindepth 1 -delete
    ;;
  Darwin-reset)
    # Copied app bundles are read-only.
    chmod -R u+w "$home"
    find "$home" -mindepth 1 -delete
    ;;
  Darwin-create)
    sudo mkdir -p "$home"
    sudo chown "$(id -u):$(id -g)" "$home"
    ;;
  Darwin-run)
    # linkGeneration installs the desktop mirrors before nix-env builds
    # user-environment. On hosted Macs keep the build job's caches for that
    # lookup, including when testing an upgrade.
    exec env HOME="$home" USER="$user" LOGNAME="$user" \
      NIX_CONFIG="${NIX_CONFIG:-}"$'\n'"substituters = https://cache.nixos.org https://cache.numtide.com https://nosugarcoffee.cachix.org" \
      "$@"
    ;;
  *)
    echo "usage: $0 create|reset|run <user> <home> [command...]" >&2
    exit 2
    ;;
esac
