#!/bin/sh
# Fabrique les deux films : sh build.sh
# Il faut ffmpeg 7+ dans le PATH et LIB = dossier de la bibliotheque lemo-opuscar.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
LIB=${LIB:-$HOME/lemo-opuscar}; export LIB
export LEMO_ANGLE=${LEMO_ANGLE-swiftshader}
mkdir -p "$HERE/out"
python3 "$HERE/plan.py"
cd "$LIB"
node core/render/events.mjs "$HERE" --size 1080x1080
"$LIB/.venv/bin/python" "$HERE/mix.py"
"$LIB/.venv/bin/python" core/render/srt.py "$HERE/out/cues.json" "$HERE/subtitles_fr.srt"
for F in ${FORMATS:-1080x1920:instagram_vertical 1080x1080:linkedin_carre}; do
  S=${F%%:*}; N=${F##*:}
  node core/render/video.mjs "$HERE" --size "$S" --fps 30 --workers 4 --out "$HERE/out/$N.mp4"
  sh core/render/mux.sh "$HERE/out/$N.mp4" "$HERE/out/mix.wav" "$HERE/recruteur_agents_$N.mp4" 30 1
done
