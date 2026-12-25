#!/usr/bin/env bash
# Join range renders (from two computers) into one video and lay the final sound under it — no re-encode.
#   bash tools/join_parts.sh out.mp4 mix.wav part_0-999.mp4 part_1000-2643.mp4
set -euo pipefail
OUT=$1; MIX=$2; shift 2; L=$(mktemp); for p in "$@"; do echo "file '$(cd "$(dirname "$p")" && pwd)/$(basename "$p")'" >> "$L"; done
ffmpeg -v error -y -f concat -safe 0 -i "$L" -c copy "${OUT%.mp4}_video.mp4"
ffmpeg -v error -y -i "${OUT%.mp4}_video.mp4" -i "$MIX" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart "$OUT"
rm -f "$L" "${OUT%.mp4}_video.mp4"; echo "→ $OUT"
