#!/bin/bash
# The recorded lines of the radio and of the people, which are not in this public git: tools/put_voices.sh <voci.tar>.
# All into audio/voices/, which git ignores; do it before a build, with the import that keeps them as they are. Without them: subtitles.
set -e
tar=$(realpath "$1"); cd "$(dirname "$0")/.."
mkdir -p audio/voices; tmp=$(mktemp -d)
tar xf "$tar" -C "$tmp"
find "$tmp" -name '*.mp3' -exec cp {} audio/voices/ \;
rm -rf "$tmp"
for f in audio/voices/*.mp3; do printf '[remap]\n\nimporter="keep"\n' > "$f.import"; done
ls audio/voices/*.mp3 | wc -l
