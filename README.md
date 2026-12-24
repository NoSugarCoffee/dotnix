<div align="center">
  <img src="logo.png" alt="dotnix" width="512"/>

  [![CI](https://img.shields.io/github/actions/workflow/status/NoSugarCoffee/dotnix/ci.yml?branch=main&label=CI)](https://github.com/NoSugarCoffee/dotnix/actions/workflows/ci.yml)
  [![nixpkgs](https://img.shields.io/badge/nixpkgs-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/NixOS/nixpkgs/tree/nixos-26.05)
  [![home-manager](https://img.shields.io/badge/home--manager-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/nix-community/home-manager/tree/release-26.05)
  [![Platforms](https://img.shields.io/badge/platforms-macOS%20%7C%20Linux-lightgrey)](#supported-platforms)
  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

  **❄️ Declarative Home Manager dotfiles for macOS & Linux — one command from a bare machine to a full dev & AI workspace ⚡**

  [Highlights](#-highlights) · [Quick Start](#-quick-start) · [Managed Packages](#-managed-packages) · [Commands](#-commands) · [Fork & Customize](#-fork--customize) · [Operational Notes](#-operational-notes)
</div>

---

## ✨ Highlights

Keeping a dev environment consistent across machines usually means scattered configs, manual installs, and "works on my machine" drift. **dotnix** declares your entire home environment — CLI tools, desktop apps, AI coding agents, shell, and toolchains — in a single Nix flake that applies reproducibly on macOS and Linux.

- **⚡ Zero-edit macOS bootstrap** — One `curl | bash` command on a brand-new Mac: installs Determinate Nix, configures China mirrors and binary caches, adapts to your `$USER` and `$HOME`, and switches with no `git` or clone required.
- **🤖 Batteries-included dev & AI stack** — Ships Claude Code (plus multi-account `claude-profile`), Codex, Cursor, Pi, Antigravity, Orca, `cua-driver`, Kitty + Zellij + Zsh, IntelliJ, Docker (`colima`), and pinned languages (`asdf`, Rust, Python, Ruby).
- **🍎 macOS-native polish** — Automatically places System Extension apps (Tailscale, OBS) in `/Applications`, locally re-signs ad-hoc Nix apps so Accessibility and Screen Recording grants survive rebuilds, and removes stale `/nix/store` duplicates from "Open With".
- **🌐 Proxy-aware with direct fallback** — Built for mainland China networks with TUNA and USTC mirrors, Clash Verge pre-bootstrapping, and a `DOTNIX_DIRECT=1` bypass for VPN or direct setups.
- **✏️ Writable local overrides** — Keeps `~/.gitconfig`, `~/.zshrc-local`, and Claude Code / Codex settings editable instead of locking everything read-only.
- **🔄 Safe rollbacks & daily CI** — Retains the previous working generation on every switch, and auto-updates flake inputs daily only after Linux + macOS fresh-home activation and smoke tests pass.

### Supported Platforms

| Platform | Architecture | Support Level | Notes |
|---|---|---|---|
| **macOS (Apple Silicon)** | `aarch64-darwin` | ✅ Full | Full desktop, AI agent, and binary cache coverage |
| **macOS (Intel)** | `x86_64-darwin` | ⚠️ Core | Builds `nur-packages` locally against 26.05; omits `llm-agents` and `macshot` |
| **Linux** | `x86_64-linux` | ✅ Full | Full CLI, dev, and AI stack (`dockerd` and `tailscaled` are host-managed) |

---

## 🚀 Quick Start

> [!IMPORTANT]
> **`zsh` is managed by dotnix.** Move any existing `~/.zshrc` aside before your first switch and put machine-local config in `~/.zshrc-local`. `~/.gitconfig` is not managed and stays untouched.

### 1. Brand-new Mac (no Nix, no `git`, no clone)

Run one command — it installs [Determinate Nix](https://install.determinate.systems/) if missing, then applies this flake to your current `$USER` and `$HOME`:

```sh
curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh | bash
```

1. **If Nix wasn't installed yet**, the script installs it and stops. Open a new terminal and re-run the same command.
2. **Re-run anytime** to pull and apply updates.

#### Proxy vs. Direct Network (macOS)

Uncached downloads (such as the Android SDK and GitHub release assets) route through the local proxy declared in `lib/proxy.nix` (`127.0.0.1:7890` by default):

| Situation | What to do |
|---|---|
| **Using Clash proxy (default)** | If nothing is listening on the port in `lib/proxy.nix`, bootstrap installs and opens Clash Verge alone, then stops. Import a subscription, select a node, and re-run the one-liner above. |
| **No proxy / TUN / system VPN** | Skip the proxy gate with `DOTNIX_DIRECT=1` using the command below. |
| **Existing machine with Clash stopped** | Bootstrap opens your installed Clash Verge instead of failing mid-download. Start a node and re-run, or switch direct with `DOTNIX_DIRECT=1` below. |
| **Custom proxy port** | Update `lib/proxy.nix` first before running bootstrap. |

Because Clash-managed shells already export `http(s)_proxy` toward `127.0.0.1:7890`, unset those variables for both `curl` and `bash` when running with `DOTNIX_DIRECT=1`:

```sh
env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY \
  curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh \
  | env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY DOTNIX_DIRECT=1 bash
```

### 2. Already Have Nix (Linux or local checkout)

Bootstrap the first switch from a local checkout (targets the `username` configured in `flake.nix` — `liangliangdai` until you fork and rename it):

```sh
# Linux
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-linux"

# macOS (Apple Silicon)
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-aarch64-darwin"

# macOS (Intel)
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-darwin"
```

### 3. Day-to-Day Updates

Once `just` is on `PATH`, `just switch` automatically adapts a local checkout to your `$USER` and `$HOME` (via `scripts/local-flake.sh`):

```sh
just switch
```

### ✅ One-Time Checklist After Your First Switch (macOS)

- **Grant privacy permissions:** In *System Settings → Privacy & Security*, grant **Accessibility** and **Screen Recording** to `/Applications/CuaDriver.app` and `kitty` (`~/Applications/Home Manager Apps`). `kitty` is re-signed locally so its grants persist across future rebuilds.
- **Approve Tailscale:** Open Tailscale in `/Applications` and approve its VPN configuration and system extension when prompted.
- **Enable Chrome extensions:** Restart Chrome and enable the newly added extensions once per profile (`⋮` menu → *New extension added*).
- **Add machine-local shell config:** Put host-specific exports or aliases in `~/.zshrc-local`.

---

## 📦 Managed Packages

| Category | 🍎 🐧 Both | 🍎 macOS only | 🐧 Linux only |
|---|---|---|---|
| **AI** | [codex](https://github.com/openai/codex) · [claude-code](https://github.com/anthropics/claude-code) (not Intel macOS) · claude-profile · [claude-desktop](https://claude.ai/download) · [pi](https://pi.dev/) · [agy](https://antigravity.google/cli) (Apple Silicon macOS and x86-64 Linux) · [apm](https://microsoft.github.io/apm/) · [ccstatusline](https://github.com/sirmalloc/ccstatusline) · [cursor-agent](https://cursor.com/cli) (not Intel macOS) · [orca](https://github.com/stablyai/orca) · [agent-access](https://github.com/bitwarden/agent-access) · [bitwarden-cli](https://bitwarden.com/help/cli/) · [grok-bot](https://x.ai/bot) · [cua-driver](https://github.com/trycua/cua/tree/main/libs/cua-driver) | — | — |
| **Terminal** | [kitty](https://sw.kovidgoyal.net/kitty/) · [zellij](https://zellij.dev/) · [zoxide](https://github.com/ajeetdsouza/zoxide) · [ripgrep](https://github.com/BurntSushi/ripgrep) · [nix-zsh-completions](https://github.com/nix-community/nix-zsh-completions) | — | — |
| **Editors** | [intellij-idea-ultimate](https://www.jetbrains.com/idea/) · [cursor](https://cursor.com/) | [pulsar](https://pulsar-edit.dev/) | — |
| **Dev** | [git](https://git-scm.com/) · [git-open](https://github.com/paulirish/git-open) · [gh](https://cli.github.com/) · [glab](https://gitlab.com/gitlab-org/cli) · [docker](https://www.docker.com/) (client) · [docker-compose](https://docs.docker.com/compose/) · [asdf](https://asdf-vm.com/) (go, nodejs, java, maven) · [pnpm](https://pnpm.io/) · [python3](https://www.python.org/) (ipython, pip) · [rust](https://www.rust-lang.org/) (cargo, rust-analyzer, clippy, rustfmt) · [ruby](https://www.ruby-lang.org/) · [just](https://just.systems/) · [android-sdk](https://developer.android.com/tools) (adb, build-tools; no emulator) · [lark-cli](https://www.npmjs.com/package/@larksuite/cli) | [colima](https://github.com/abiosoft/colima) · [cocoapods](https://cocoapods.org/) | — |
| **Browsers** | — | [google-chrome](https://www.google.com/chrome/) · [ego-lite](https://github.com/citrolabs/ego-lite) | — |
| **Screen** | [obs-studio](https://obsproject.com/) | [macshot](https://github.com/sw33tLie/macshot) (not Intel macOS; not installed on x86_64-darwin) | — |
| **Chat** | [discord](https://discord.com/) (not ARM Linux) | — | — |
| **Network** | [clash-verge-rev](https://www.clashverge.dev/) · [inetutils](https://www.gnu.org/software/inetutils/) (telnet and other network tools) | [tailscale](https://tailscale.com/) (app + CLI) | [tailscale](https://tailscale.com/) (CLI + daemon) |
| **Utilities** | — | [vicinae](https://vicinae.com/) (Apple Silicon) · [scroll-reverser](https://pilotmoon.com/scrollreverser/) · [doubaoime](https://shurufa.doubao.com/pc) (豆包输入法, pending nur-packages) · [cida](https://github.com/Xuanwo/cida) · [digup](https://github.com/ARahim3/DigUp) | [copyq](https://hluk.github.io/CopyQ/) |

> Packages come from `nixpkgs` 26.05 (plus `nixpkgs-unstable` for fast-moving apps like Cursor and macshot), [NoSugarCoffee/nur-packages](https://github.com/NoSugarCoffee/nur-packages) (cached on `nosugarcoffee.cachix.org`, updated 4× daily), and [numtide/llm-agents.nix](https://github.com/numtide/llm-agents.nix) (cached on `cache.numtide.com`).

---

## 🔧 Commands

| Command | Description |
|---|---|
| `just switch` | Apply the Home Manager configuration for the current platform |
| `just build` | Build the activation package without switching |
| `just generations` | List available Home Manager generations |
| `just update` | Update all flake inputs (`flake.lock`) |
| `just show` | Show flake outputs |
| `just test` | Run the Python test suite with CI's bash, rsync, and GNU coreutils |
| `just lint` | Run CI's linters (checks only, changes nothing) |

> [!TIP]
> **Safe rollbacks & garbage collection:** Each successful switch retains both the current and previous working Home Manager generations, plus the pre-switch user profile, so an intermediate removal never overwrites your rollback slot. Run `just generations` to view them. A weekly Nix job reclaims unreferenced store paths automatically — run `nix store gc` to reclaim disk space sooner.

---

## 🍴 Fork & Customize

### 1. Rebrand in One Line

`username` in `flake.nix` is the single source of truth — `homeConfigurations`, `home.username`, `homeDirectory`, and CI all read from it directly or via `nix eval --raw .#username`:

```nix
let
  username = "liangliangdai";
```

Fork the repo and change just that string. If you also want the `curl | bash` one-liner to pull from your fork, update `repo` and `branch` in `scripts/bootstrap-macos.sh` (and `lib/proxy.nix` if your proxy uses another port).

> [!NOTE]
> Keep both `username` and `homeDirectory` on **one line** in `flake.nix`: `scripts/bootstrap-macos.sh` and `scripts/local-flake.sh` rewrite them line-by-line via `scripts/inject-account.sh` and fail loudly if either pattern doesn't match.

### 2. Enable Automated Daily Flake Updates

[`.github/workflows/flake-update.yml`](.github/workflows/flake-update.yml) opens a daily PR bumping `flake.lock` and queues squash auto-merge so updates only land once CI passes — never directly to `main`. Three repository settings are required for this to work end to end:

| Setting | Requirement | Why |
|---|---|---|
| **`UPDATE_PAT` secret** | Fine-grained PAT (or other long-lived token) with `contents: write` and `pull-requests: write` — **not** a GitHub App installation token (expires after 1 hour) | Falling back to `GITHUB_TOKEN` holds `pull_request` CI runs for manual approval, preventing unattended auto-merge |
| **Allow auto-merge** | Enabled in repository *Settings → General* | Without it, `gh pr merge --auto` fails instead of queuing the merge |
| **Branch protection on `main`** | Require `lint`, `build-linux`, and `build-macos` checks from [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Ensures auto-merge waits until every check is green |

---

## 📝 Operational Notes

### Shell, Config & AI Tooling

- **Writable Codex & Claude Code settings:** A switch seeds missing config files and resets only the keys declared in `apps/codex/managed.toml` and `apps/claude-code/settings.nix`, keeping the rest writable.
- **Multiple Claude Code accounts (`claude-profile`):** `claude-profile NAME [args…]` runs `claude` signed in to a separate account under `~/.claude-profiles/NAME`, symlinking everything else from `~/.claude` and syncing MCP servers and per-project state through `~/.claude.json` around each run. Concurrent `claude` or profile runs merge per MCP server and per project on exit when uncontended; two processes can still race when replacing `~/.claude.json`, with last writer winning for the same server or project field.
- **`cua-driver`:** Installed from [NoSugarCoffee/nur-packages](https://github.com/NoSugarCoffee/nur-packages) (MIT). A switch installs the CLI and links its skill pack at `~/.claude/skills/cua-driver` (Claude Code) and `~/.agents/skills/cua-driver` (Codex, Pi, and Cursor) without registering an MCP server (agents invoke `cua-driver call`, and [dotai](https://github.com/NoSugarCoffee/dotai) owns any MCP server list). On macOS, the signed `CuaDriver.app` is copied directly to `/Applications/CuaDriver.app` (not symlinked and not duplicated in `~/Applications/Home Manager Apps`); an existing unstamped copy there is left untouched. Re-grant Accessibility and Screen Recording if a future pin changes its code signature. Run `cua-driver skills install` to link the pack into any other detected agent.
- **Chrome external extensions:** IDs in `apps/google-chrome/default.nix` register as Chrome external extensions. After a switch and Chrome restart, each profile downloads them from the Web Store in a disabled state until enabled once (`⋮` menu → *New extension added*). After that, each profile controls them independently, and a removed extension stays removed there. Dropping an ID stops it from reaching new profiles, but profiles with Chrome Sync will reinstall it unless removed manually on the **chrome://extensions** page.

### macOS Apps, Signing & Services

- **Clean "Open With" menu:** After copying apps, each switch registers real copies in `~/Applications/Home Manager Apps` and Home Manager-owned apps in `/Applications`, then unregisters matching `/nix/store` bundles while preserving apps from other profiles and rollback generations. Opening a store bundle directly can re-register it; run `bash scripts/refresh-macos-apps.sh` to clean the menu without switching or deleting generations.
- **System Extension apps go to `/Applications`:** Bundles containing `<App>.app/Contents/Library/SystemExtensions` (such as Tailscale and OBS) are copied to `/Applications` automatically so macOS allows their extensions to activate.
- **Stable local code signing for ad-hoc apps:** Nix builds such as `kitty` carry an ad-hoc signature that changes on every rebuild, silently invalidating macOS privacy grants. A switch re-signs copies in `~/Applications/Home Manager Apps` with a self-signed `dotnix local code signing` certificate in `~/Library/Keychains/login.keychain-db`. The first switch migrating an app changes its identity once (requiring one final re-grant for `kitty`), after which grants survive every rebuild. In headless or CI environments without a login keychain, activation warns and leaves the copy ad-hoc signed.
- **Docker on macOS (`colima`):** A launchd agent starts the `colima` VM at login; resize it anytime with `colima stop && colima start --cpu 4 --memory 8`. On Linux, the Docker daemon is a host system service outside this flake's scope.
- **Tailscale:** On macOS, dotnix installs the standalone app in `/Applications` — launch it after switching and approve its VPN configuration and system extension. On Linux, it installs `tailscale` and `tailscaled`; the host must run `tailscaled` as a system service before `tailscale up` can connect.

### Languages, Package Sources & Network

- **Language toolchains (`asdf` + nixpkgs):** `apps/asdf/default.nix` pins explicit versions of Go, Node.js, Java, and Maven. Python comes from nixpkgs instead because `asdf` compiles it from source.
- **Third-party package sets:** macOS app repacks (OBS, Clash Verge, Pulsar, Vicinae, …) come from [NoSugarCoffee/nur-packages](https://github.com/NoSugarCoffee/nur-packages) (rebuilt 4× daily and cached on `nosugarcoffee.cachix.org` for Apple Silicon and Linux; Intel Macs build supported pins locally against 26.05). AI agents come from [numtide/llm-agents.nix](https://github.com/numtide/llm-agents.nix) (no Intel Mac builds). Neither requires manual maintenance beyond `nix flake update`.
- **China binary cache mirrors:** `scripts/bootstrap-macos.sh` adds TUNA and USTC substituters (SJTU is excluded due to stalls on large NARs). Verify with `nix config show | grep substitut`.
- **macOS build-time daemon proxy:** Bootstrap configures `impure-env` in `/etc/nix/nix.custom.conf` from `lib/proxy.nix` so build-time fetches (Android SDK archives, GitHub release assets) go through Clash. On an existing installation, apply it with `bash scripts/nix-daemon-proxy.sh` (keep Clash running) or clear it with `DOTNIX_DIRECT=1 bash scripts/nix-daemon-proxy.sh`.

---

## 📄 License

MIT — see [LICENSE](LICENSE).
