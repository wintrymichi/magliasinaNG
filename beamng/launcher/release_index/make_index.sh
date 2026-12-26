#!/bin/bash
# The published releases of the repository in one small file, in the shape of GitHub's API answer: the launcher reads it
# (as releases.json of the release "launcher", a plain download) when GitHub refuses its API requests.
#   make_index.sh FILE            writes FILE
#   make_index.sh FILE --publish  and puts it on the release "launcher" when something changed
# Needs gh with a token (GH_TOKEN, GH_REPO).
set -euo pipefail
OUT=$1
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
REPO=${GH_REPO:-$GITHUB_REPOSITORY}
# --paginate: the drafts come first and fill whole pages
gh api --paginate "repos/$REPO/releases?per_page=100" > "$TMP/all.json"
# releases.json itself stays out, or the file would change at every run
jq -s -c '[add[] | select(.draft | not) | {tag_name, name, body, draft, prerelease, published_at, created_at,
  assets: [.assets[] | select(.state == "uploaded" and .name != "releases.json")
           | {name, size, digest, updated_at, browser_download_url}]}]' "$TMP/all.json" > "$OUT"
jq -e 'any(.[]; .tag_name == "launcher" and any(.assets[]; .name == "MagliasinaNG.exe" and .digest != null))
       and any(.[]; (.prerelease | not) and any(.assets[]; .name | startswith("magliaso_pura")))' "$OUT" > /dev/null \
  || { echo "no launcher or no stable map in the list: not published"; exit 1; }
echo "$(jq length "$OUT") releases, $(stat -c %s "$OUT") bytes"
[ "${2:-}" = "--publish" ] || exit 0
if curl -fsSL -o "$TMP/old.json" "https://github.com/$REPO/releases/download/launcher/releases.json" && cmp -s "$TMP/old.json" "$OUT"; then
  echo "unchanged"
  exit 0
fi
cp "$OUT" "$TMP/releases.json"
gh release upload launcher "$TMP/releases.json" --clobber --repo "$REPO"
echo "published"
