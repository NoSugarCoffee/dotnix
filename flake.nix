{
  description = "Home Manager configuration for personal desktop tools and CLI.";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

    # Package set for macOS. nixos-26.05 advances once the NixOS (Linux) tests
    # pass, without waiting for Hydra's darwin builds, so it can pin a revision
    # whose darwin binaries aren't cached yet and every `just switch` compiles
    # them (#338: gh, docker, bitwarden-cli, nodejs). This branch advances only
    # after the darwin jobset passes.
    nixpkgs-darwin.url = "github:NixOS/nixpkgs/nixpkgs-26.05-darwin";

    # For packages not yet in the stable release branch (e.g. macshot).
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

    home-manager = {
      url = "github:nix-community/home-manager/release-26.05";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Source of prebuilt AI-agent packages that nixpkgs doesn't carry or
    # carries late (apm, ccstatusline, claude-desktop, codex, grok, grok-bot,
    # orca, pi). grok also exposes the cursor-agent / agent CLIs.
    # Intentionally *not* following our nixpkgs: its packages are built
    # against its own nixpkgs-unstable pin and cached on cache.numtide.com,
    # which only hits when the revisions match.
    llm-agents.url = "github:numtide/llm-agents.nix";

    # Our own packages that nixpkgs lacks or ships Linux-only (mostly macOS
    # app repacks), kept current upstream 4x daily and cached on
    # nosugarcoffee.cachix.org. Not following our nixpkgs, for the same
    # reason as llm-agents: the cache only hits on its own pin.
    nur-packages.url = "github:NoSugarCoffee/nur-packages";
  };
  outputs =
    {
      nixpkgs,
      nixpkgs-darwin,
      nixpkgs-unstable,
      home-manager,
      llm-agents,
      nur-packages,
      ...
    }:
    let
      # Single source of truth for the account this config is applied to.
      # Fork this repo: change just this string.
      #
      # This is the default for checkouts, CI and `just`. A new machine never
      # has to change it: `scripts/bootstrap-macos.sh` rewrites this very line
      # to the machine's $USER in a throwaway copy of the source. Keep it on
      # ONE line -- that rewrite is line-level.
      username = "liangliangdai";

      inherit (nixpkgs) lib;
      systems = [
        "x86_64-linux"
        "aarch64-darwin"
        "x86_64-darwin"
      ];
      forAllSystems = lib.genAttrs systems;
      # nixpkgs-unstable (26.11) throws while evaluating on x86_64-darwin, so
      # that import stays inside the non-Intel branch of each attribute.
      # `// lib.optionalAttrs (final.stdenv.hostPlatform.system != ...)` at
      # this overlay's root recurses: the fixpoint needs the attribute names
      # before stdenv exists. Intel keeps the 26.05 attributes. macshot is
      # not in 26.05, so it is null there and the module omits it.
      extraPackagesOverlay =
        final: prev:
        let
          system = final.stdenv.hostPlatform.system;
          unstable = mkPkgsUnstable system;
        in
        {
          # NoSugarCoffee/nur-packages under its own namespace, prebuilt for
          # the systems it ships. nixpkgs-unstable dropped x86_64-darwin, so
          # there its overlay builds them against our 26.05 instead (the pins
          # keep their Intel hashes); either way only what the system supports.
          nosugarcoffee =
            nur-packages.packages.${system}
              or (lib.filterAttrs (
                _: lib.meta.availableOn final.stdenv.hostPlatform
              ) (nur-packages.overlays.default final prev).nosugarcoffee);
          # code-cursor from unstable: the stable branch pins 3.5.17, dozens of
          # releases behind upstream, and Cursor nags to update on every launch.
          macshot = if system == "x86_64-darwin" then prev.macshot or null else unstable.macshot;
          code-cursor = if system == "x86_64-darwin" then prev.code-cursor else unstable.code-cursor;
          codex = llm-agents.packages.${system}.codex or prev.codex;
        };
      mkPkgsUnstable =
        system:
        import nixpkgs-unstable {
          inherit system;
          config.allowUnfree = true;
        };
      mkPkgs =
        { system, extraOverlays }:
        import (if lib.hasSuffix "darwin" system then nixpkgs-darwin else nixpkgs) {
          inherit system;
          config.allowUnfree = true;
          overlays = [ extraPackagesOverlay ] ++ extraOverlays;
        };
      mkHomeConfiguration =
        { system, extraOverlays }:
        let
          isDarwin = lib.hasSuffix "darwin" system;
          homeDirectory = if isDarwin then "/Users/${username}" else "/home/${username}";
          # llm-agents.nix only builds for x86_64-linux, aarch64-linux and
          # aarch64-darwin; on x86_64-darwin it has no packages at all.
          # Skip names the selected system does not ship instead of vendoring
          # our own.
          llmAgentsPackages = lib.optionals (llm-agents.packages ? ${system}) (
            lib.attrVals (lib.filter (name: llm-agents.packages.${system} ? ${name}) [
              "antigravity-cli"
              "apm"
              "ccstatusline"
              "claude-code"
              "claude-desktop"
              "grok"
              "grok-bot"
              "orca"
            ]) llm-agents.packages.${system}
          );
          # llm-agents only ships pi for aarch64-darwin and Linux; x86_64-darwin
          # has no package, so the module below is skipped on Intel Macs.
          piPackage =
            if (llm-agents.packages ? ${system}) && (llm-agents.packages.${system} ? pi) then
              llm-agents.packages.${system}.pi
            else
              null;
        in
        home-manager.lib.homeManagerConfiguration {
          pkgs = mkPkgs { inherit system extraOverlays; };
          extraSpecialArgs = {
            inherit
              llmAgentsPackages
              piPackage
              username
              homeDirectory
              ;
          };
          modules = [ ./home.nix ];
        };
    in
    {
      apps = forAllSystems (
        system:
        let
          homeManagerApp = {
            type = "app";
            program = "${home-manager.packages.${system}.default}/bin/home-manager";
          };
        in
        {
          default = homeManagerApp;
          home-manager = homeManagerApp;
        }
      );

      # Exposed so CI and bootstrap-macos.sh can read the fork's username
      # via `nix eval --raw .#username` instead of duplicating the string.
      inherit username;

      homeConfigurations = {
        ${username} = mkHomeConfiguration {
          system = "x86_64-linux";
          extraOverlays = [ ];
        };
        "${username}-x86_64-linux" = mkHomeConfiguration {
          system = "x86_64-linux";
          extraOverlays = [ ];
        };
        "${username}-aarch64-darwin" = mkHomeConfiguration {
          system = "aarch64-darwin";
          extraOverlays = [ ];
        };
        "${username}-x86_64-darwin" = mkHomeConfiguration {
          system = "x86_64-darwin";
          extraOverlays = [ ];
        };
      };

      # What CI builds for a hand-written pull request: the configuration
      # above with stand-ins (ci/stubs.nix) for the large unfree packages
      # that no binary cache has. Building the real ones means downloading
      # them from their vendor and repacking them on the runner every time.
      # Pushes to main, the weekly run and the flake-update PR (which is what
      # moves their versions) still build homeConfigurations, so a broken
      # download shows up there.
      pullRequestHomeConfigurations =
        let
          extraOverlays = [ (import ./ci/stubs.nix) ];
        in
        {
          "${username}-x86_64-linux" = mkHomeConfiguration {
            system = "x86_64-linux";
            inherit extraOverlays;
          };
          "${username}-aarch64-darwin" = mkHomeConfiguration {
            system = "aarch64-darwin";
            inherit extraOverlays;
          };
        };

      devShells = forAllSystems (
        system:
        let
          pkgs = mkPkgs {
            inherit system;
            extraOverlays = [ ];
          };
        in
        {
          # No compiler: on macOS it brings an Apple SDK whose xcrun looks git up on
          # PATH. When that git is a wrapper that calls Apple's git, such as git-ai,
          # the two start each other until the machine has no processes left.
          default = pkgs.mkShellNoCC {
            packages = [ pkgs.just ];
          };
        }
      );
    };
}
