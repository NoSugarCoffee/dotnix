{
  config,
  homeDirectory,
  lib,
  pkgs,
  ...
}:
let
  scroll-reverser = pkgs.nosugarcoffee.scroll-reverser or null;
in
{
  home.packages = lib.optional (scroll-reverser != null) scroll-reverser;
  # Scroll Reverser only reverses scroll direction while its process is
  # running, so it has to come up with the login session. Run the copied
  # bundle rather than the store path so macOS does not stamp com.apple.macl
  # on /nix/store and block garbage collection on older Nix versions.
  launchd.agents.scroll-reverser = lib.mkIf (scroll-reverser != null) {
    enable = true;
    config = {
      ProgramArguments = [
        "${homeDirectory}/${config.targets.darwin.copyApps.directory}/Scroll Reverser.app/Contents/MacOS/Scroll Reverser"
      ];
      RunAtLoad = true;
      KeepAlive = false;
      ProcessType = "Interactive";
    };
  };
}
