<div align="center">
  <img src="logo.png" alt="dotnix" width="512"/>

  [![nixpkgs](https://img.shields.io/badge/nixpkgs-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/NixOS/nixpkgs/tree/nixos-26.05)
  [![home-manager](https://img.shields.io/badge/home--manager-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/nix-community/home-manager/tree/release-26.05)
  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

  **Declarative Home Manager dotfiles for macOS (Apple Silicon / Intel) and Linux (x86_64).**
</div>

## Quick Start

**New Mac** (no Nix, `git`, or clone needed — installs [Determinate Nix](https://install.determinate.systems/) and applies for `$USER`):

```sh
curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh | bash
```

- Open a new terminal and re-run if Nix was just installed.
- Uses `lib/proxy.nix` (`127.0.0.1:7890`) by default; if no proxy is running, bootstrap opens Clash Verge first — import a subscription and re-run.

<details>
<summary>No proxy / VPN (<code>DOTNIX_DIRECT=1</code>)</summary>

```sh
env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY \
  curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh \
  | env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY DOTNIX_DIRECT=1 bash
```

</details>

**Already have Nix** (first switch from a checkout; uses `username` in `flake.nix`):

```sh
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-linux"     # Linux
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-aarch64-darwin"   # macOS (Apple Silicon)
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-darwin"    # macOS (Intel)
```

**Day-to-day updates:** `just switch` (adapts to `$USER`/`$HOME` automatically via `scripts/local-flake.sh`).

**Before & after your first switch:**
- Move `~/.zshrc` aside first (`zsh` is managed; put local overrides in `~/.zshrc-local`; `~/.gitconfig` is untouched).
- **macOS:** grant *Accessibility* & *Screen Recording* to `/Applications/CuaDriver.app` and `kitty` (`~/Applications/Home Manager Apps`), approve Tailscale in `/Applications`, and enable Chrome extensions per profile.

## Managed Packages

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

## Commands

| Command | Description |
|---|---|
| `just switch` | Apply the configuration (keeps current + previous working generation) |
| `just build` | Build without switching |
| `just generations` | List Home Manager generations |
| `just update` | Update flake inputs |
| `just show` | Show flake outputs |
| `just test` | Run tests with CI's bash, rsync, and GNU coreutils |
| `just lint` | Run CI's linters (read-only) |

## Fork

Set `username` in `flake.nix` (keep `username` and `homeDirectory` single-line for `scripts/inject-account.sh`), and update `repo`/`branch` in `scripts/bootstrap-macos.sh` or `lib/proxy.nix` if needed.

For daily auto-update PRs ([`.github/workflows/flake-update.yml`](.github/workflows/flake-update.yml)), set a fine-grained `UPDATE_PAT` secret (`contents: write`, `pull-requests: write`), enable **Allow auto-merge**, and require `lint`, `build-linux`, and `build-macos` on `main`.

## Notes

- **Writable configs & multi-account Claude:** Codex (`apps/codex/managed.toml`) and Claude Code (`apps/claude-code/settings.nix`) stay writable outside managed keys; `claude-profile NAME` runs separate Claude accounts under `~/.claude-profiles/NAME`.
- **Runtimes & services:** `apps/asdf/default.nix` pins Go, Node.js, Java, and Maven (Python comes from nixpkgs). Docker runs via `colima` on macOS (`colima stop && colima start --cpu 4 --memory 8`) and host `dockerd` on Linux; Linux Tailscale requires host `tailscaled`.
- **macOS scripts:** Toggle build-time daemon proxy with `bash scripts/nix-daemon-proxy.sh` (`DOTNIX_DIRECT=1` to clear); clean duplicate `/nix/store` Open With entries with `bash scripts/refresh-macos-apps.sh`. `kitty` is locally re-signed so privacy grants survive rebuilds.
- **Extra sources & mirrors:** [NoSugarCoffee/nur-packages](https://github.com/NoSugarCoffee/nur-packages) (macOS repacks), [numtide/llm-agents.nix](https://github.com/numtide/llm-agents.nix) (AI agents, no Intel Mac), and TUNA/USTC mirrors via macOS bootstrap.

## License

MIT — see [LICENSE](LICENSE).
