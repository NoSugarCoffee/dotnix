# AGENTS.md

Guidance for AI coding agents (Claude Code, Cursor, Codex, and others) working in this
repository. `CLAUDE.md` is a symlink to this file, kept only because Claude Code looks for
that filename specifically — there is a single source of truth here, so the two can't drift.

See `README.md` for what the repo is, supported systems, managed packages, commands, and the
rationale for asdf / mirrors / kitty / zellij. This file only covers things that aren't in the
README.

## Layout

One directory per app under `apps/<name>/`: `default.nix` is its home-manager module (packages,
config, launchd, activation), and its config files sit beside it. `home.nix` imports every
`apps/*` directory automatically, so adding an app is adding a directory. This repo holds no
package definitions (see "Packages nixpkgs lacks" below). Shared bits live in `lib/` (proxy
values, `managed_settings.py`).

`ci/` holds what CI runs after building: `fresh-home.sh` activates into an empty home (a real
account on Linux), `activation_log.py` fails on any warning or error the activation prints (a
harmless CI-only line goes in `activation-allowlist.txt` with its reason), `smoke.py` runs every
tool in `key-tools.toml` and checks the app bundles, and `report.py` writes the plain-Chinese
per-layer table to the run summary. A new key command or app goes in `key-tools.toml`.

## macOS app placement

`home.activation.copyApps` in `home.nix` copies every `home.packages` app bundle into
`~/Applications/Home Manager Apps`, except bundles containing `Contents/Library/SystemExtensions`
(VPN, virtual camera, driver), which go to `/Applications`. macOS only activates a system
extension from there; elsewhere it fails, and Tailscale's standalone app even aborts at launch.
Routing is keyed on the bundle, so a new app with a system extension needs no opt-in. Don't add
per-app symlinks or activation steps to work around placement. Ownership of an `/Applications`
copy is an xattr (`home-manager.copied`) on the `.app` directory, written before rsync and
again after as a defensive restamp (the copy does not pass `-X`/`-A`).
`~/.local/state/home-manager/copied-system-apps` is only an index for cleanup; a sweep of
`/Applications` also removes sentinel-owned bundles whose sidecar was lost. A bundle without
that xattr is left alone, except a one-time adopt of a sidecar-only copy from before this
sentinel whose `CFBundleIdentifier` matches the store app (so Tailscale/OBS installed from
`main` keep updating). A hand-replace with a different id drops the stale sidecar. Same-id
hand-replace is indistinguishable from that adopt and is overwritten. The store copy stays in
`~/Applications/Home Manager Apps` when we skip. Replacing a running app that already has an
active system extension may need a reboot or relaunch before macOS loads the new bundle.

## Packages nixpkgs lacks

Never add a `package.nix` here. A package nixpkgs doesn't have (or ships Linux-only) comes
from one of two flake inputs, prebuilt and cached for the systems they ship (not Intel macOS):

- **AI agents → `llm-agents`** (`github:numtide/llm-agents.nix`), below.
- **Everything else → `nur-packages`** ([NoSugarCoffee/nur-packages](https://github.com/NoSugarCoffee/nur-packages),
  ours): add `pkgs/<name>/package.nix` (+ `pin.json` for a release download) there; it is
  updated 4× daily and cached on `nosugarcoffee.cachix.org`. Here it appears as
  `pkgs.nosugarcoffee.<name>`, holding only what the system supports, so modules take it with
  `lib.optional (pkgs.nosugarcoffee ? <name>) pkgs.nosugarcoffee.<name>`. On x86_64-darwin,
  which nixpkgs-unstable dropped, that set comes from its overlay against our 26.05 and builds
  locally. A new package reaches dotnix once the lock moves: `flake-update.yml`'s daily PR
  merges after CI, or run `nix flake update nur-packages` yourself.

### AI agent packages

Prefer prebuilt packages from the `llm-agents` flake input over vendoring our own derivations.

Wire new agents by adding their attribute name to the `llmAgentsPackages` list in `flake.nix`.
Names missing on a system are skipped automatically — do not cover a platform gap that
`llm-agents` does not ship yet with a derivation of our own, here or in `nur-packages`.

Currently taken from `llm-agents`: `antigravity-cli`, `apm`, `ccstatusline`, `claude-code`,
`claude-desktop`, `codex`, `grok` (also provides `cursor-agent` / `agent`), `grok-bot`,
`orca`. Keep the README managed-packages table in sync when that set changes.

## Boundary with dotai

dotnix installs programs and their settings (binaries, apps, Claude Code / Codex / Pi settings),
plus anything that ships with a program, such as the skill pack a package bundles: link it from
the module so it moves with the installed version. [dotai](https://github.com/NoSugarCoffee/dotai)
owns what agents are told: rules, global instructions, authored and vendored skills, hooks and
MCP server lists. Don't register MCP servers or pin standalone skills here.

## Public repo

No work-internal hostnames, tokens, or identities in commits or PR bodies. Work-specific git
identity lives in an untracked `~/.gitconfig-local` that home-manager includes conditionally.

## Constraints on the assistant's shell

- **`git add` new files before `nix build`.** The flake source is the git tree; untracked
  `apps/*/` files are invisible to the build until staged.
- **`sudo` can't prompt for a password here — not even via `!`.** A `!` command has no
  terminal either, so `! sudo …` fails the same way. Anything needing sudo (bootstrap,
  `scripts/nix-daemon-proxy.sh`, some fixes) must be run by the user in their own terminal; give them the
  exact command and ask them to report back.
- **`home-manager switch` needs macOS "App Management" permission** for the terminal it runs
  in, which the assistant's shell lacks. When activation is needed, ask the user to run
  `! just switch` themselves.

## Workflow

- **Feature branch → PR → squash-merge → local reset.** `gh pr merge N --squash --delete-branch`,
  then `git reset --hard origin/main` locally.
- **Use a git worktree, not `git switch`, when opening a second PR while the current branch has
  in-flight work.** `git worktree add ../dotnix-<slug> -b feat/<slug> main` keeps the two
  checkouts physically separate and avoids stash/pop churn.
- **Commits and PRs only on explicit request.** Draft the change, show the diff, wait for
  "commit" / "open a PR".
- **Keep the README managed-packages table in sync with `apps/`.** A PR-reviewer bot flags
  drift on every PR — if a package is added or removed in an app module, update the table in
  the same commit.

## Agent skills and workflows

### Issue tracker

Issues live in GitHub Issues on NoSugarCoffee/dotnix, via the `gh` CLI. See
`docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels are used as-is (`needs-triage`, `needs-info`, `ready-for-agent`,
`ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` plus `docs/adr/` at the repo root, both created when first
needed. See `docs/agents/domain.md`.

## Cursor Cloud specific instructions

Cloud Agent VMs do not run systemd, so Nix is a single-user install (`--no-daemon`), not the
Determinate multi-user daemon `scripts/bootstrap-macos.sh` configures on macOS. Login shells
source `/etc/profile.d/nix.sh`, a copy of the installer's script: Home Manager replaces
`~/.nix-profile`, and the copy still adds `$HOME/.nix-profile/bin` to `PATH`. `nix` is also
linked into `/usr/local/bin`.

`~/.config/nix/nix.conf` trusts `cache.nixos.org`, `cache.numtide.com`,
`nosugarcoffee.cachix.org`, `pi.cachix.org`, and `nix-community.cachix.org`, with
cache.nixos.org first. `apps/nix/default.nix` prefers the China mirrors on a desktop; those
are the wrong order from this network. `cache.numtide.com` is what keeps llm-agents' `pi` (and the other
pinned agents) from building from source.

- Tests: `nix develop -c just test` from the flake root. `just` is only in the devShell.
  The recipe uses host `python3` and nixpkgs bash, rsync, and coreutils.
- Lint: `nix develop -c just lint`. It runs `scripts/lint.sh`: `statix`, `deadnix`, `nixfmt`,
  `ruff`, and `shellcheck` from this flake's nixpkgs. The last three see only files git tracks,
  so `git add` new files first.
- Linux closure, same as `build-linux`: `nix build .#homeConfigurations.$(nix eval --raw .#username)-x86_64-linux.activationPackage`.
  `nix flake check` does not instantiate `home.packages`; the lint job evaluates those
  separately.
- Do not run `just switch` here. It applies the personal account in `flake.nix`, installs
  asdf languages under that home, and the managed shell exports `HTTP_PROXY` and
  `HTTPS_PROXY` at `127.0.0.1:7890`. Nothing listens on that port, so later commands in
  that shell miss the network. User systemd is absent, and activation skips it.
