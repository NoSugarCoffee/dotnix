{
  homeDirectory,
  config,
  lib,
  pkgs,
  ...
}:
let
  vicinae = pkgs.nosugarcoffee.vicinae or null;
  dataDirectory = "${homeDirectory}/.local/share/vicinae";
  snippets = "${dataDirectory}/snippets/snippets.json";
in
lib.mkIf (vicinae != null) {
  home.packages = [ vicinae ];

  # Its alias in managed.json refers to this file name.
  xdg.dataFile."vicinae/scripts/google-search.sh".source = ./google-search.sh;

  # Home Manager's own programs.vicinae asserts Linux.
  # Vicinae saves settings changed in its own UI to this file, so it stays
  # writable and only the keys in managed.json are reset on each switch.
  home.activation.vicinaeManagedSettings =
    lib.hm.dag.entryBetween [ "setupLaunchAgents" ] [ "writeBoundary" ]
      ''
        $DRY_RUN_CMD ${pkgs.python3}/bin/python3 ${../../lib/managed_settings.py} \
          --format json --managed ${./managed.json} \
          --mode 644 "$HOME/.config/vicinae/settings.json"
      '';

  launchd.agents = {
    vicinae = {
      enable = true;
      config = {
        ProgramArguments = [
          "${homeDirectory}/${config.targets.darwin.copyApps.directory}/Vicinae.app/Contents/MacOS/Vicinae"
        ];
        RunAtLoad = true;
        KeepAlive = false;
        ProcessType = "Interactive";
      };
    };
    # Snippets can hold secrets and this repo is public, so they live only in
    # Vicinae's own file. launchd reruns this whenever that file changes.
    vicinae-snippet-commands = {
      enable = true;
      config = {
        ProgramArguments = [
          "${pkgs.python3}/bin/python3"
          "${./snippet_commands.py}"
          snippets
          "${dataDirectory}/scripts"
        ];
        RunAtLoad = true;
        WatchPaths = [ snippets ];
      };
    };
  };
}
