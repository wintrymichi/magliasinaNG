#!/usr/bin/env bash
# Only the branch `ticino` writes into the drafts every version of the map is made from. A workflow calls it before it writes:
#   bash beamng/ticino/draft_guard.sh <draft tag>
# On another branch it stops when the tag is one of the common drafts: those of beamng/ticino/zones_release.txt as it stands on
# `ticino` now (not as the branch has it), the swap drafts, the whole map. 2026-12-31: a push of a branch restarted from ticino
# started a zone build that replaced or cut off five finished zones of ticino-zones-v39.
# Needs GH_TOKEN, GH_REPO, GITHUB_REF_NAME. DRAFT_GUARD_LIST: a file instead of the list on `ticino` (tests).
set -euo pipefail
tag=${1:?draft tag}
if [ "${GITHUB_REF_NAME:?}" = ticino ]; then exit 0; fi
if [ -n "${DRAFT_GUARD_LIST:-}" ]; then
  list=$(cat "$DRAFT_GUARD_LIST")
else
  # no answer: stop, rather than write without knowing
  for t in 5 20 60 0; do
    list=$(gh api -H "Accept: application/vnd.github.raw+json" "repos/$GH_REPO/contents/beamng/ticino/zones_release.txt?ref=ticino") && break
    [ "$t" != 0 ] || { echo "::error::draft_guard: the list of the common drafts could not be read"; exit 1; }
    sleep "$t"
  done
fi
common=$(printf '%s\n' "$list" | awk '!/^[[:space:]]*#/ && NF {print $1}')
[ -n "$common" ] || { echo "::error::draft_guard: the list of the common drafts is empty"; exit 1; }
if printf '%s\n' "$common" ticino-zones-swap malcantone-swap ticino-completo | grep -qxF -- "$tag"; then
  echo "::error::the branch $GITHUB_REF_NAME may not write into $tag: only ticino does. Name a draft of your own (zone builds: the first line of beamng/ticino/zones_release.txt)"
  exit 1
fi
