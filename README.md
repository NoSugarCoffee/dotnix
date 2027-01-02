<div align="center">
  <img src="logo.png" alt="dotnix" width="512"/>

  [![nixpkgs](https://img.shields.io/badge/nixpkgs-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/NixOS/nixpkgs/tree/nixos-26.05)
  [![home-manager](https://img.shields.io/badge/home--manager-26.05-5277C3?logo=nixos&logoColor=white)](https://github.com/nix-community/home-manager/tree/release-26.05)
  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

  **Personal Home Manager dotfiles for Linux + macOS — reproducible, declarative, zero drift.**
</div>

---

## 📖 Overview

Keeping a home environment consistent across machines usually means scattered configs, manual
installs, and "works on my machine" drift. This flake declares the entire home environment as
code — packages, dotfiles, and tool configs all version-controlled in one place — so one
command applies a fully reproducible setup on any supported machine.

## 🚀 Quick start

**New Mac (no Nix, `git`, or clone)** — installs [Determinate Nix](https://install.determinate.systems/) if missing and applies this flake for `$USER`:

```sh
curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh | bash
```

- Open a new terminal and re-run if Nix was just installed; re-run anytime to update.
- Uses `lib/proxy.nix` (`127.0.0.1:7890`). If nothing listens, opens Clash Verge — or, when the daemon already routes there, exits telling you to start Clash or use `DOTNIX_DIRECT=1`.
- If a managed shell still exports those proxy vars and Clash is down, `curl` fails before bootstrap — use the direct command below (it unsets them).

<details>
<summary>No proxy / VPN / dead shell proxy (<code>DOTNIX_DIRECT=1</code>)</summary>

```sh
env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY \
  curl -fsSL https://raw.githubusercontent.com/NoSugarCoffee/dotnix/main/scripts/bootstrap-macos.sh \
  | env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY DOTNIX_DIRECT=1 bash
```

</details>

**Already have Nix** — first switch from a checkout (targets `username` in `flake.nix`):

```sh
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-linux"     # Linux
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-aarch64-darwin"   # macOS (Apple Silicon)
nix run .#home-manager -- switch --flake ".#$(nix eval --raw .#username)-x86_64-darwin"    # macOS (Intel)
```

**Day to day:**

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
| **Utilities** | [obsidian](https://obsidian.md/) | [vicinae](https://vicinae.com/) (Apple Silicon) · [scroll-reverser](https://pilotmoon.com/scrollreverser/) · [doubaoime](https://shurufa.doubao.com/pc) (豆包输入法, pending nur-packages) · [cida](https://github.com/Xuanwo/cida) · [digup](https://github.com/ARahim3/DigUp) | [copyq](https://hluk.github.io/CopyQ/) |

## 🔧 Commands

| Command | Description |
|---------|-------------|
| `just switch` | Apply the configuration (keeps current + previous working generation) |
| `just build` | Build without switching |
| `just generations` | Show Home Manager generations |
| `just update` | Update flake inputs |
| `just show` | Show flake outputs |
| `just test` | Run the Python tests with CI's bash, rsync and GNU coreutils |
| `just lint` | Run CI's linters (checks only, changes nothing) |

## 🍴 Fork

Change `username` in `flake.nix` (keep `username` and `homeDirectory` on one line each for `scripts/inject-account.sh`):

```nix
let
  username = "liangliangdai";
```

For no-clone bootstrap from your fork, curl your fork’s raw `scripts/bootstrap-macos.sh` URL (not upstream); keep that script’s `repo` / `branch` matching the fork.

To enable daily auto-update PRs ([`.github/workflows/flake-update.yml`](.github/workflows/flake-update.yml)), add a fine-grained `UPDATE_PAT` secret (`contents: write`, `pull-requests: write`), turn on **Allow auto-merge**, and require `lint`, `build-linux`, and `build-macos` on `main`.

## 📝 Notes

- **Shell & git:** Move `~/.zshrc` aside before switching (`zsh` is managed; local overrides go in `~/.zshrc-local`). `~/.gitconfig` is unmanaged.
- **AI configs:** Codex (`apps/codex/managed.toml`), Claude Code (`apps/claude-code/settings.nix`), and Antigravity CLI (`apps/antigravity-cli/managed.json`) stay writable outside managed keys; use `claude-profile NAME` for separate Claude accounts.
- **macOS setup:** After the first switch, grant Accessibility and Screen Recording to `/Applications/CuaDriver.app` and `kitty`, approve Tailscale in `/Applications`, then restart Chrome and enable new extensions per profile. Docker runs via `colima` (`colima stop && colima start --cpu 4 --memory 8`).
- **Runtimes & extra packages:** `apps/asdf/default.nix` pins Go, Node, Java, and Maven (Python comes from nixpkgs). Non-nixpkgs packages come from [NoSugarCoffee/nur-packages](https://github.com/NoSugarCoffee/nur-packages) (x86_64-darwin builds locally via its overlay) and [numtide/llm-agents.nix](https://github.com/numtide/llm-agents.nix) (no Intel Mac builds).

### Go build cache

The `go` wrapper in `~/.local/share/dotnix/go/bin` delegates to the next Go toolchain on PATH.
It sets `-trimpath` so identical packages can share build output across checkout paths. For
debugging with absolute source paths, use `go build -trimpath=false`. The wrapper preserves
explicit `GOFLAGS` options and a custom `GOCACHE` in the environment. Services that set their
own PATH can prepend the same wrapper directory.

All projects share one `dotnix-go-build` directory under `~/Library/Caches` on macOS or
`~/.cache` on Linux. Inspect it with `python3 -I ~/.local/share/dotnix/go/cache.py --report`.
The separate hourly Orca automation uses `--needed` as its precheck and `--apply` to trim.
Home Manager installs the scripts. On a new host, configure the schedule in Orca.

At 50 GB, cleanup removes the least recently used entries until about 30 GB remain.
Below 80 GB of free disk space it can remove more. The thresholds are soft because cleanup
defers while a wrapped build holds the cache lock. Custom caches and downloaded modules
stay outside the cleanup scope.

## 📄 License

MIT — see [LICENSE](LICENSE).
