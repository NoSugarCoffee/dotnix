{
  config,
  homeDirectory,
  lib,
  pkgs,
  ...
}:
let
  # The app's CLI finds its bundle identifier through the path it was invoked by; run from the
  # symlink in bin/ it finds no Info.plist and aborts, so exec it from inside the bundle.
  # Prefer the copied app (/Applications when copyApps installed it there for its
  # SystemExtension, or Home Manager Apps) over the store bundle so running the CLI does
  # not stamp com.apple.macl onto /nix/store.
  darwinCli = lib.hiPrio (
    pkgs.writeShellScriptBin "tailscale" ''
      if [ -x "/Applications/Tailscale.app/Contents/MacOS/Tailscale" ] \
        && /usr/bin/xattr -p home-manager.copied "/Applications/Tailscale.app" >/dev/null 2>&1; then
        exec "/Applications/Tailscale.app/Contents/MacOS/Tailscale" "$@"
      fi
      for candidate in \
        "${homeDirectory}/${config.targets.darwin.copyApps.directory}/Tailscale.app/Contents/MacOS/Tailscale" \
        "${pkgs.tailscale-gui}/Applications/Tailscale.app/Contents/MacOS/Tailscale"; do
        if [ -x "$candidate" ]; then
          exec "$candidate" "$@"
        fi
      done
      echo "tailscale: bundle executable not found" >&2
      exit 1
    ''
  );
in
{
  # The macOS app includes its own CLI and sets up the VPN extension on first launch.
  # Linux needs a system-level tailscaled service, managed by the host OS.
  home.packages =
    if pkgs.stdenv.isDarwin then
      [
        pkgs.tailscale-gui
        darwinCli
      ]
    else
      [ pkgs.tailscale ];
}
