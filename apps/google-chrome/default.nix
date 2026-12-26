{
  config,
  lib,
  pkgs,
  homeDirectory,
  ...
}:
{
  home.packages = lib.optionals pkgs.stdenv.isDarwin [ pkgs.google-chrome ];
  home.file."Applications/Google Chrome.app" = lib.mkIf pkgs.stdenv.isDarwin {
    source = config.lib.file.mkOutOfStoreSymlink "${homeDirectory}/${config.targets.darwin.copyApps.directory}/Google Chrome.app";
  };
  # Not programs.google-chrome.extensions: on Darwin those links live in
  # ~/Library/Application Support/Google/Chrome/External Extensions, which macOS
  # TCC locks (com.apple.macl) once Chrome runs. Non-Full-Disk-Access terminals
  # then fail linkGeneration with EPERM and no prompt; see #423.
}
