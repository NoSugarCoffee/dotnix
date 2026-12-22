# Called by Home Manager with the profile and its pre-switch store path.
set -eu
profile=$1
previous=$2
keep=$3

# A failed activation can leave a newer generation than the last working
# home. Package replacement can also create a remove-only generation.
# Match the saved target so neither takes the rollback slot.
current=$(readlink "$profile")
current=${current##*/}
drop=()
previousId=0
for link in "$profile"-[0-9]*-link; do
  [[ -L $link && ${link##*/} != "$current" ]] || continue
  id=${link#"$profile"-}
  id=${id%-link}
  [[ $id =~ ^[0-9]+$ ]] || continue
  if [[ $link -ef $previous ]] && (( id > previousId )); then
    previousId=$id
  fi
  drop[id]=$id
done

if (( previousId == 0 )); then
  # First activation, unchanged home, or missing previous generation.
  exec nix-env --profile "$profile" --delete-generations "+$keep"
fi

# Keep the prior working generation even on rollback, when it is newer.
unset 'drop[previousId]'
if (( ${#drop[@]} )); then
  nix-env --profile "$profile" --delete-generations "${drop[@]}"
fi
