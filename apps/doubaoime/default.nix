{
  config,
  lib,
  pkgs,
  ...
}:
let
  doubaoime = pkgs.nosugarcoffee.doubaoime or null;
in
{
  # Input methods are not ordinary apps: macOS ignores bundles outside
  # /Library/Input Methods/. Do not put the package in home.packages (that
  # would only mirror a useless copy under ~/Applications).
  home.activation.doubaoIme = lib.mkIf (doubaoime != null && pkgs.stdenv.isDarwin) (
    lib.hm.dag.entryAfter [ "copyApps" ] ''
      sourceApp=${lib.escapeShellArg "${doubaoime}/Applications/DoubaoIme.app"}
      dest=${lib.escapeShellArg "/Library/Input Methods/DoubaoIme.app"}
      destParent=$(dirname "$dest")
      staging="$destParent/.DoubaoIme.app.hm-new"
      marker=${lib.escapeShellArg "${config.xdg.stateHome}/home-manager/doubaoime-app-source"}

      copySentinelAttr=home-manager.copied
      copySentinelFile=.home-manager-copied

      hasCopySentinel() {
        local app="$1"
        if [[ "$(uname -s)" == Darwin ]]; then
          /usr/bin/xattr -p "$copySentinelAttr" "$app" >/dev/null 2>&1
        else
          [[ -f "$app/$copySentinelFile" ]]
        fi
      }

      stampApp() {
        local app="$1" value="$2"
        if [[ "$(uname -s)" != Darwin ]]; then
          printf '%s' "$value" > "$app/$copySentinelFile"
          return 0
        fi
        if [[ -O "$app" ]] || [[ -w "$app" ]]; then
          /usr/bin/xattr -w "$copySentinelAttr" "$value" "$app"
        else
          sudo /usr/bin/xattr -w "$copySentinelAttr" "$value" "$app"
        fi
      }

      canWriteDestParent() {
        [[ -w "$destParent" ]]
      }

      runPrivileged() {
        if canWriteDestParent; then
          "$@"
        else
          sudo "$@"
        fi
      }

      stopLocalImeProcesses() {
        /usr/bin/pkill -x DoubaoIme 2>/dev/null || true
        /usr/bin/pkill -x DoubaoImeSettings 2>/dev/null || true
        /usr/bin/pkill -x OceanIme 2>/dev/null || true
      }

      if [[ -e "$dest" ]] && ! hasCopySentinel "$dest"; then
        warnEcho "doubaoime: $dest already exists and was not placed by home-manager; leaving it in place"
      elif [[ -d "$dest" && "$(readlink "$marker" 2>/dev/null || true)" == "$sourceApp" ]]; then
        :
      elif [[ -v DRY_RUN ]]; then
        echo "would install $sourceApp to $dest" >&2
      else
        $DRY_RUN_CMD mkdir -p "$(dirname "$marker")"
        if ! canWriteDestParent && ! sudo -n true 2>/dev/null; then
          warnEcho "doubaoime: $destParent requires administrator rights; run \`just switch\` in Terminal so sudo can install the input method"
        else
          stopLocalImeProcesses
          $DRY_RUN_CMD runPrivileged rm -rf "$staging"
          if ! $DRY_RUN_CMD runPrivileged /usr/bin/ditto "$sourceApp" "$staging"; then
            warnEcho "doubaoime: copying DoubaoIme.app to $destParent failed"
          elif ! $DRY_RUN_CMD runPrivileged /bin/chmod -R u+rwX,g+rwX,o+rX "$staging"; then
            warnEcho "doubaoime: could not set permissions on the staged input method"
            $DRY_RUN_CMD runPrivileged rm -rf "$staging" || warnEcho "doubaoime: could not remove $staging"
          elif ! $DRY_RUN_CMD /usr/bin/codesign --verify --deep --strict "$staging"; then
            warnEcho "doubaoime: copied DoubaoIme.app failed signature verification; the previous input method was left in place"
            $DRY_RUN_CMD runPrivileged rm -rf "$staging" || warnEcho "doubaoime: could not remove $staging"
          elif ! stampApp "$staging" "$sourceApp"; then
            warnEcho "doubaoime: failed to stamp DoubaoIme.app; leaving the previous input method in place"
            $DRY_RUN_CMD runPrivileged rm -rf "$staging" || warnEcho "doubaoime: could not remove $staging"
          else
            if [[ -d "$dest" ]]; then
              stopLocalImeProcesses
              $DRY_RUN_CMD runPrivileged rm -rf "$dest"
            fi
            if $DRY_RUN_CMD runPrivileged /usr/bin/chown -R root:staff "$staging" \
              && $DRY_RUN_CMD runPrivileged mv "$staging" "$dest"; then
              stampApp "$dest" "$sourceApp"
              /usr/bin/xattr -d -r com.apple.quarantine "$dest" 2>/dev/null || true
              $DRY_RUN_CMD ln -sfn "$sourceApp" "$marker"
              warnEcho "doubaoime: enable 豆包输入法 under System Settings → Keyboard → Input Sources; you may need to log out and back in"
            else
              warnEcho "doubaoime: failed to move DoubaoIme.app into $destParent"
              $DRY_RUN_CMD runPrivileged rm -rf "$staging" || true
            fi
          fi
        fi
      fi
    ''
  );
}
