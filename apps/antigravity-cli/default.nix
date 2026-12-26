{ lib, pkgs, ... }:
{
  # The agy binary comes from llm-agents (see flake.nix). Antigravity CLI
  # writes its own settings.json at 0600, so it cannot be a store symlink;
  # managed_settings.py resets only the declared keys on every switch and
  # leaves other user and machine keys writable.
  home.activation.antigravityCliSettings = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    $DRY_RUN_CMD ${pkgs.python3}/bin/python3 ${../../lib/managed_settings.py} \
      --format json --managed ${./managed.json} \
      --mode 600 "$HOME/.gemini/antigravity-cli/settings.json"
  '';
}
