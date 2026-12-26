`3ef86ab571a83def63c9bcfd64089ccd7d5179282a7fcff138021e2345203fd0`

The module defines a Home Manager activation step after `writeBoundary`. It invokes `lib/managed_settings.py` with JSON format, the adjacent `managed.json`, mode 600, and `$HOME/.gemini/antigravity-cli/settings.json`. The activation updates declared keys while preserving other writable user settings. The `agy` binary is supplied through the `llm-agents` package argument in `flake.nix`.
