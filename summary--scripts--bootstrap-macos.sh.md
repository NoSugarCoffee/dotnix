hash: 1608b021d2f52f20f4a3e0d4e696d36cf48342c5d62d5a07ebc712fc8e692dcb
macOS-only bootstrap installs Determinate Nix if absent, downloads a temporary source archive, injects USER/HOME, configures daemon caches and proxy planning, then runs the matching Home Manager configuration. DOTNIX_DIRECT bypasses proxy setup.
