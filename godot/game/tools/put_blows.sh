#!/bin/bash
# The crash sounds that may not be in git: tools/put_blows.sh <suoni_schianti_file.tar>. All into audio/blows/, which git ignores; do it before a build.
set -e
tar=$(realpath "$1"); cd "$(dirname "$0")/.."
mkdir -p audio/blows; tmp=$(mktemp -d)
tar xf "$tar" -C "$tmp"
find "$tmp" -name '*.ogg' -exec cp {} audio/blows/ \;
rm -rf "$tmp"; ls audio/blows/*.ogg | wc -l
