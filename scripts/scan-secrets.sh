#!/usr/bin/env bash
# Cover new files even before the first commit. Never print matched content.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
image=zricethezav/gitleaks@sha256:cdbb7c955abce02001a9f6c9f602fb195b7fadc1e812065883f695d1eeaba854
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
mkdir "$scratch/tree"
run_scan() {
  docker run --user "$(id -u):$(id -g)" --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
    --mount "type=bind,src=$scratch/tree,dst=/source,readonly" "$image" dir /source \
    --no-banner --redact=100 --exit-code 21
}
# Check detection and distinguish a finding from a broken scanner.
python3 -c 'import string; print("api_key =", string.ascii_letters[::2] + string.digits)' > "$scratch/tree/fixture.txt"
status=0
run_scan >"$scratch/probe.log" 2>&1 || status=$?
if [[ $status != 21 ]]; then
  echo "Gitleaks detection self-test failed (exit $status)" >&2
  exit 1
fi
echo "Gitleaks synthetic detection passed"
rm -- "$scratch/tree/fixture.txt"
git ls-files --cached --others --exclude-standard --deduplicate -z |
  while IFS= read -r -d '' file; do
    if [[ -f "$file" && ! -L "$file" ]]; then
      printf '%s\0' "$file"
    fi
  done | tar --null --no-recursion -T - -cf - | tar xf - -C "$scratch/tree"
echo "Scanning tracked and non-ignored untracked files"
run_scan
if git rev-parse --verify HEAD >/dev/null 2>&1; then
  echo "Scanning all available Git history"
  docker run --user "$(id -u):$(id -g)" --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
    -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/source \
    --mount "type=bind,src=$(git rev-parse --absolute-git-dir),dst=/source/.git,readonly" \
    "$image" git /source --log-opts=--all --no-banner --redact=100
else
  echo "No commits available for history scanning"
fi
