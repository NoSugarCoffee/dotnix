<div align="center">
  <img src="logo.png" alt="dotnix" width="512"/>

  [![nixpkgs](https://img.shields.io/badge/nixpkgs-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/NixOS/nixpkgs/tree/nixos-26.05)
  [![home-manager](https://img.shields.io/badge/home--manager-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/nix-community/home-manager/tree/release-26.05)
  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

  **Personal Home Manager dotfiles for Linux + macOS — reproducible, declarative, zero drift.**
</div>

---

## 📖 Overview

Declares packages, dotfiles, and tool configs in one Nix flake so a single command applies the same setup on Linux and macOS.

## 🚀 Quick start

**New machine, no Nix installed** — installs [Determinate Nix](https://install.determinate.systems/) if missing and applies this flake for `$USER` (no clone or `git` needed):

```sh
curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh | bash
```

- Open a new terminal and re-run if Nix was just installed; re-run anytime to update.
- Without a proxy listening on `lib/proxy.nix` (`127.0.0.1:7890`), bootstrap opens Clash Verge first — import a subscription and re-run.
- Skip the proxy (direct / VPN) with `DOTNIX_DIRECT=1`, unsetting any shell proxy vars first:

```sh
env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY \
  curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh \
  | env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY DOTNIX_DIRECT=1 bash
```

**Already have Nix, no home-manager yet** — first switch from a checkout (targets `username` in `flake.nix`):

```sh
# Linux
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-linux"

# macOS (Apple Silicon)
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-aarch64-darwin"

# macOS (Intel)
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-darwin"
```

**Day to day** — once `just` is on PATH:

```sh
just switch
```

## 📦 Managed packages

| | 🍎 🐧 Both | 🍎 macOS only | 🐧 Linux only |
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

## 🔧 Commands

| Command | Description |
|---------|-------------|
| `just switch` | Apply the configuration |
| `just build` | Build without switching |
| `just generations` | Show Home Manager generations |
| `just update` | Update flake inputs |
| `just show` | Show flake outputs |
| `just test` | Run the Python tests with CI's bash, rsync and GNU coreutils |
| `just lint` | Run CI's linters (checks only, changes nothing) |

Each switch keeps the current and previous working generation for rollback (`just generations`). Weekly Nix GC reclaims unused store paths (`nix store gc` to run sooner).

## 🔄 Automated flake updates

[`.github/workflows/flake-update.yml`](.github/workflows/flake-update.yml) opens a daily PR bumping `flake.lock` and enables squash auto-merge once CI passes. Required repository settings:

- **`UPDATE_PAT` secret** — fine-grained PAT (`contents: write`, `pull-requests: write`); `GITHUB_TOKEN` holds PR CI for manual approval.
- **Allow auto-merge** enabled in repository Settings → General.
- **Branch protection on `main`** requiring `lint`, `build-linux`, and `build-macos`.

## 🍴 Fork

`username` in `flake.nix` is the single source of truth — fork and change just that line:

```nix
let
  username = "liangliangdai";
```

Keep `username` and `homeDirectory` on **one** line each (`scripts/inject-account.sh` rewrites them line-by-line for `scripts/bootstrap-macos.sh`).

## 📝 Notes

- **Shell & git:** Move `~/.zshrc` aside before switching (`zsh` is managed; local config goes in `~/.zshrc-local`). `~/.gitconfig` is unmanaged.
- **AI configs:** Codex (`apps/codex/managed.toml`) and Claude Code (`apps/claude-code/settings.nix`) stay writable outside managed keys. Use `claude-profile NAME [args…]` for separate Claude accounts.
- **macOS permissions:** After switching, grant Accessibility and Screen Recording to `/Applications/CuaDriver.app` and `kitty` (`~/Applications/Home Manager Apps`), approve Tailscale in `/Applications`, and enable new Chrome extensions per profile.
- **Docker & Tailscale:** macOS uses `colima` (resize with `colima stop && colima start --cpu 4 --memory 8`) and standalone Tailscale. On Linux, both `dockerd` and `tailscaled` are host services.
- **Languages & extra packages:** `apps/asdf/default.nix` pins Go, Node, Java, and Maven (Python comes from nixpkgs). Packages nixpkgs lacks come from [NoSugarCoffee/nur-packages](https://github.com/NoSugarCoffee/nur-packages) and [numtide/llm-agents.nix](https://github.com/numtide/llm-agents.nix) (no Intel Mac builds).
- **macOS utilities:** Toggle the build-time daemon proxy on an existing install with `bash scripts/nix-daemon-proxy.sh` (`DOTNIX_DIRECT=1` to clear); clean duplicate Open With entries with `bash scripts/refresh-macos-apps.sh`.

## 📄 License

MIT — see [LICENSE](LICENSE).
