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
      backup="$destParent/.DoubaoIme.app.hm-backup"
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
          /usr/bin/sudo /usr/bin/xattr -w "$copySentinelAttr" "$value" "$app"
        fi
      }

      canWriteDestParent() {
        [[ -w "$destParent" ]]
      }

      runPrivileged() {
        if canWriteDestParent; then
          "$@"
        else
          /usr/bin/sudo "$@"
        fi
      }

      runAsRoot() {
        /usr/bin/sudo "$@"
      }

      sudoAvailable() {
        if [[ -t 0 ]]; then
          /usr/bin/sudo -v 2>/dev/null
        else
          /usr/bin/sudo -n true 2>/dev/null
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
        if ! sudoAvailable; then
          warnEcho "doubaoime: $destParent requires administrator rights; run \`just switch\` in an interactive Terminal to install the input method"
        else
          hadBackup=0
          restoreBackup() {
            if (( hadBackup )); then
              stopLocalImeProcesses
              runAsRoot rm -rf "$dest" 2>/dev/null || true
              if runAsRoot mv "$backup" "$dest"; then
                :
              else
                warnEcho "doubaoime: failed to restore the previous input method from $backup"
              fi
              hadBackup=0
            fi
          }

          installCandidate=0
          [[ ! -e "$dest" ]] && installCandidate=1
          if [[ -d "$dest" ]] && hasCopySentinel "$dest"; then installCandidate=1; fi
          if (( installCandidate )); then
            $DRY_RUN_CMD runPrivileged rm -rf "$staging"
            if ! $DRY_RUN_CMD runPrivileged /usr/bin/ditto "$sourceApp" "$staging"; then
              warnEcho "doubaoime: copying DoubaoIme.app to $destParent failed"
            elif ! $DRY_RUN_CMD runAsRoot /bin/chmod -R u+rwX,go+rX "$staging"; then
              warnEcho "doubaoime: could not set permissions on the staged input method"
              $DRY_RUN_CMD runPrivileged rm -rf "$staging" || true
            elif ! $DRY_RUN_CMD /usr/bin/codesign --verify --deep --strict "$staging"; then
              warnEcho "doubaoime: copied DoubaoIme.app failed signature verification; the previous input method was left in place"
              $DRY_RUN_CMD runPrivileged rm -rf "$staging" || true
            elif ! stampApp "$staging" "$sourceApp"; then
              warnEcho "doubaoime: failed to stamp DoubaoIme.app; leaving the previous input method in place"
              $DRY_RUN_CMD runPrivileged rm -rf "$staging" || true
            elif ! $DRY_RUN_CMD runAsRoot /usr/bin/chown -R root:wheel "$staging"; then
              warnEcho "doubaoime: could not set ownership on the staged input method"
              $DRY_RUN_CMD runPrivileged rm -rf "$staging" || true
            else
              stopLocalImeProcesses
              if [[ -d "$dest" ]] && hasCopySentinel "$dest"
              then
                $DRY_RUN_CMD runAsRoot rm -rf "$backup"
                if $DRY_RUN_CMD runAsRoot mv "$dest" "$backup"; then
                  hadBackup=1
                else
                  warnEcho "doubaoime: could not back up the existing input method; leaving it in place"
                  $DRY_RUN_CMD runPrivileged rm -rf "$staging" || true
                fi
              fi
              if (( hadBackup )) || [[ ! -e "$dest" ]]; then
                if $DRY_RUN_CMD runAsRoot mv "$staging" "$dest"; then
                  stampApp "$dest" "$sourceApp"
                  runAsRoot /usr/bin/xattr -d -r com.apple.quarantine "$dest" 2>/dev/null || true
                  $DRY_RUN_CMD runAsRoot rm -rf "$backup"
                  hadBackup=0
                  $DRY_RUN_CMD ln -sfn "$sourceApp" "$marker"
                  warnEcho "doubaoime: enable 豆包输入法 under System Settings → Keyboard → Input Sources; you may need to log out and back in"
                else
                  warnEcho "doubaoime: failed to move DoubaoIme.app into $destParent"
                  $DRY_RUN_CMD runPrivileged rm -rf "$staging" || true
                  restoreBackup
                fi
              elif [[ -d "$staging" ]]; then
                $DRY_RUN_CMD runPrivileged rm -rf "$staging" || true
              fi
            fi
          fi
        fi
      fi
    ''
  );
}
