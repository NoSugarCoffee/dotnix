<div align="center">
  <img src="logo.png" alt="dotnix" width="512"/>

  [![nixpkgs](https://img.shields.io/badge/nixpkgs-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/NixOS/nixpkgs/tree/nixos-26.05)
  [![home-manager](https://img.shields.io/badge/home--manager-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/nix-community/home-manager/tree/release-26.05)
  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

  **Declarative Home Manager dotfiles for macOS (Apple Silicon / Intel) and Linux (x86_64).**
</div>

---

## Quick Start

> [!IMPORTANT]
> **`zsh` is managed.** Move any existing `~/.zshrc` aside before your first switch; machine-local config goes in `~/.zshrc-local`. `~/.gitconfig` is not managed.

### New Mac (no Nix, no `git`, no clone)

Installs [Determinate Nix](https://install.determinate.systems/) if missing and applies this flake for your `$USER`:

```sh
curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh | bash
```

- **First run without Nix:** open a new terminal after Nix installs and re-run the same command.
- **With proxy (default):** if nothing listens on `lib/proxy.nix` (`127.0.0.1:7890`), bootstrap installs and opens Clash Verge first — import a subscription, select a node, and re-run.
- **Without proxy / VPN (`DOTNIX_DIRECT=1`):** clear any existing shell proxy vars and bypass Clash:

```sh
env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY \
  curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh \
  | env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY DOTNIX_DIRECT=1 bash
```

### Already Have Nix (Linux or local checkout)

Targets `username` in `flake.nix` (`liangliangdai` until forked):

```sh
# Linux
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-linux"

# macOS (Apple Silicon)
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-aarch64-darwin"

# macOS (Intel)
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-darwin"
```

### Day-to-Day Updates

Once `just` is on `PATH` (automatically adapts to `$USER`/`$HOME` via `scripts/local-flake.sh`):

```sh
just switch
```

### After Your First Switch (macOS)

- **Privacy permissions:** Grant *Accessibility* and *Screen Recording* to `/Applications/CuaDriver.app` and `kitty` (`~/Applications/Home Manager Apps`). `kitty` is re-signed locally so grants survive rebuilds.
- **Tailscale:** Open Tailscale in `/Applications` and approve its VPN configuration and system extension.
- **Chrome extensions:** Restart Chrome and enable newly added extensions once per profile (`⋮` → *New extension added*).

---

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

---

## Commands

| Command | Description |
|---|---|
| `just switch` | Apply the configuration |
| `just build` | Build without switching |
| `just generations` | Show Home Manager generations |
| `just update` | Update flake inputs |
| `just show` | Show flake outputs |
| `just test` | Run the Python tests with CI's bash, rsync, and GNU coreutils |
| `just lint` | Run CI's linters (checks only, changes nothing) |

Each switch keeps the current and previous working generation for rollback (`just generations`). Weekly Nix GC reclaims unused store paths (`nix store gc` to run sooner).

---

## Fork

Change one line in `flake.nix` — `homeConfigurations`, `home.username`, `homeDirectory`, and CI all read from it:

```nix
let
  username = "liangliangdai";
```

Keep `username` and `homeDirectory` on **one** line each (`scripts/inject-account.sh` rewrites them line-by-line). Update `repo`/`branch` in `scripts/bootstrap-macos.sh` if using the one-liner from your fork, and `lib/proxy.nix` for a different proxy port.

**Automated daily updates** ([`.github/workflows/flake-update.yml`](.github/workflows/flake-update.yml)) open a daily PR and auto-merge after CI passes when three repo settings are enabled:
- `UPDATE_PAT` secret — fine-grained PAT with `contents: write` and `pull-requests: write` (not a GitHub App token)
- **Allow auto-merge** enabled in repository *Settings → General*
- **Branch protection on `main`** requiring `lint`, `build-linux`, and `build-macos`

---

## Key Notes

- **Writable configs:** Codex (`apps/codex/managed.toml`) and Claude Code (`apps/claude-code/settings.nix`) stay writable outside their managed keys; `~/.gitconfig` is untouched; local shell config goes in `~/.zshrc-local`.
- **Multiple Claude Code accounts:** `claude-profile NAME [args…]` runs a separate account under `~/.claude-profiles/NAME`, sharing `~/.claude` and syncing MCP/project state through `~/.claude.json`.
- **Docker & Tailscale:** macOS runs Docker via `colima` (resize with `colima stop && colima start --cpu 4 --memory 8`) and standalone Tailscale in `/Applications`. On Linux, both `dockerd` and `tailscaled` are host services.
- **Languages:** `apps/asdf/default.nix` pins Go, Node.js, Java, and Maven; Python comes from nixpkgs.
- **macOS utilities:** Toggle build-time daemon proxy on an existing install with `bash scripts/nix-daemon-proxy.sh` (or `DOTNIX_DIRECT=1 bash scripts/nix-daemon-proxy.sh` to clear); clean duplicate `/nix/store` Open With entries with `bash scripts/refresh-macos-apps.sh`.
- **Extra packages & mirrors:** macOS repacks come from [NoSugarCoffee/nur-packages](https://github.com/NoSugarCoffee/nur-packages) (`nosugarcoffee.cachix.org`), AI agents from [numtide/llm-agents.nix](https://github.com/numtide/llm-agents.nix) (no Intel Mac builds), and macOS bootstrap adds TUNA/USTC mirrors (`nix config show | grep substitut`).

---

## License

MIT — see [LICENSE](LICENSE).
