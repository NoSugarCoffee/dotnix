# Stand-ins that pull-request CI builds instead of the large packages it would
# otherwise download from their vendors on every run: unfree, so no binary
# cache has them (see pullRequestHomeConfigurations in flake.nix). Pushes to
# main, the weekly run and the flake-update PR still build the real ones.
#
# Each stand-in keeps the attribute path, command names and app bundle names
# of the real package, so the modules, activation (copyApps, the Tailscale
# system-extension routing) and ci/smoke.py's checks exercise the same wiring.
# A command prints a line saying it is a stand-in and exits 0; an app bundle is
# a complete bundle whose executable does the same.
final: prev:
let
  inherit (final) lib;

  mkStub =
    {
      real,
      bins,
      apps,
      extraCommands,
    }:
    final.runCommand "${real.pname or real.name}-ci-stub"
      {
        inherit (real) version;
        pname = real.pname or real.name;
        meta = lib.optionalAttrs (real ? meta.mainProgram) { inherit (real.meta) mainProgram; };
      }
      ''
        stubScript() {
          printf '#!/bin/sh\necho "%s %s (CI stand-in for the real package)"\n' \
            ${lib.escapeShellArg (real.pname or real.name)} ${lib.escapeShellArg real.version} > "$1"
          chmod +x "$1"
        }
        mkdir -p "$out/bin"
        ${lib.concatMapStrings (bin: ''
          stubScript "$out/bin/${bin}"
        '') bins}
        ${lib.concatMapStrings (app: ''
          bundle="$out/Applications/${app.name}"
          mkdir -p "$bundle/Contents/MacOS"
          printf '%s\n' \
            '<?xml version="1.0" encoding="UTF-8"?>' \
            '<plist version="1.0"><dict>' \
            '<key>CFBundleExecutable</key><string>${app.executable}</string>' \
            '<key>CFBundleIdentifier</key><string>${app.identifier}</string>' \
            '<key>CFBundleName</key><string>${lib.removeSuffix ".app" app.name}</string>' \
            '<key>CFBundlePackageType</key><string>APPL</string>' \
            '</dict></plist>' > "$bundle/Contents/Info.plist"
          stubScript "$bundle/Contents/MacOS/${app.executable}"
        '') apps}
        ${extraCommands}
      '';

  darwinOnly = list: lib.optionals final.stdenv.hostPlatform.isDarwin list;
in
{
  google-chrome = mkStub {
    real = prev.google-chrome;
    bins = [
      "google-chrome"
      "google-chrome-stable"
    ];
    apps = darwinOnly [
      {
        name = "Google Chrome.app";
        executable = "Google Chrome";
        identifier = "com.google.Chrome";
      }
    ];
    extraCommands = "";
  };

  code-cursor = mkStub {
    real = prev.code-cursor;
    bins = [ "cursor" ];
    apps = darwinOnly [
      {
        name = "Cursor.app";
        executable = "Cursor";
        identifier = "com.todesktop.230313mzl4w4u92";
      }
    ];
    extraCommands = "";
  };

  jetbrains = prev.jetbrains // {
    idea = mkStub {
      real = prev.jetbrains.idea;
      bins = [ "idea" ];
      apps = darwinOnly [
        {
          name = "IntelliJ IDEA.app";
          executable = "idea";
          identifier = "com.jetbrains.intellij";
        }
      ];
      extraCommands = "";
    };
  };

  # apps/tailscale runs the app's own binary as the CLI, and copyApps sends a
  # bundle with a system extension to /Applications; keep both true.
  tailscale-gui = mkStub {
    real = prev.tailscale-gui;
    bins = [ ];
    apps = [
      {
        name = "Tailscale.app";
        executable = "Tailscale";
        identifier = "io.tailscale.ipn.macsys";
      }
    ];
    extraCommands = ''
      mkdir -p "$out/Applications/Tailscale.app/Contents/Library/SystemExtensions/io.tailscale.ipn.macsys.network-extension.systemextension"
    '';
  };

  # apps/android-sdk calls androidenv.override, then composeAndroidPackages,
  # and links libexec/android-sdk.
  androidenv =
    let
      androidsdk = mkStub {
        real = {
          pname = "androidsdk";
          version = "ci";
        };
        bins = [
          "adb"
          "sdkmanager"
        ];
        apps = [ ];
        extraCommands = ''
          mkdir -p "$out/libexec/android-sdk/platform-tools"
          ln -s "$out/bin/adb" "$out/libexec/android-sdk/platform-tools/adb"
        '';
      };
      stub = {
        override = _: stub;
        composeAndroidPackages = _: { inherit androidsdk; };
      };
    in
    stub;
}
