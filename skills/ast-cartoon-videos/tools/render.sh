#!/usr/bin/env bash
# ast-cartoon-videos · render a film from the engine (Remotion + three.js). Works on macOS, Linux, Windows (Git Bash / WSL), Colab, cloud VMs.
#   bash tools/render.sh                         → R36 example, full film with its sound   (out/<SHORT>_final.mp4)
#   SHORT=my_film COMP=MyFilmFinal bash tools/render.sh
#   TEST=1 …     first second only (check the setup)      SCALE=0.5 …  half size draft
#   GL=angle …   with a graphics card (fast)               GL=swangle (default, CPU only, works everywhere)
#   FRAMES=0-999 …  one range (for splitting a render across two computers; join with tools/join_parts.sh)
#   BOARD=1 …    the storyboard frames (composition <COMP base>Storyboard) as PNGs in out/board
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT/engine"
SHORT=${SHORT:-r36_never_stop}; COMP=${COMP:-R36Final}; GL=${GL:-swangle}
command -v node >/dev/null || { echo "Node.js 18+ is needed: https://nodejs.org"; exit 1; }
node -e 'process.exit(parseInt(process.versions.node)>=18?0:1)' || { echo "Node.js 18+ is needed, found $(node -v)"; exit 1; }
[ -d node_modules ] || npm ci --no-audit --no-fund
[ -f public/sky/kloppenheim_06_puresky_2k.hdr ] || npm run fetch-assets
npx remotion browser ensure >/dev/null
CORES=$( (nproc || sysctl -n hw.ncpu) 2>/dev/null || echo 2 ); CONC=${CONC:-$(( CORES > 2 ? CORES - 1 : 1 ))}
ARGS=(--gl="$GL" --concurrency="$CONC" --timeout=240000); [ -n "${SCALE:-}" ] && ARGS+=(--scale="$SCALE")
mkdir -p out
if [ -n "${BOARD:-}" ]; then rm -rf out/board; npx remotion render "shorts/$SHORT/index.ts" "${COMP%Final}Storyboard" out/board --sequence "${ARGS[@]}"; echo "storyboard frames → engine/out/board"; exit 0; fi
if [ -n "${TEST:-}" ]; then OUT=out/${SHORT}_test.mp4; ARGS+=(--frames=0-29); elif [ -n "${FRAMES:-}" ]; then OUT=out/${SHORT}_part_${FRAMES}.mp4; ARGS+=(--frames="$FRAMES"); else OUT=out/${SHORT}_final.mp4; fi
echo "Rendering $COMP → engine/$OUT (gl=$GL, $CONC parallel tabs)…"; START=$(date +%s)
npx remotion render "shorts/$SHORT/index.ts" "$COMP" "$OUT" "${ARGS[@]}"
echo "Done in $(( $(date +%s) - START )) s → $ROOT/engine/$OUT"
