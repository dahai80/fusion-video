#!/usr/bin/env bash
# Re-render existing section codes at 1080p60 (no LLM calls) and merge.
# Usage: sh render_final.sh <CASES-topic-dir-name>
set -eu
cd "$(dirname "$0")"

TOPIC="$1"
: "${TOPIC:?usage: sh render_final.sh <topic-dir-name-under-CASES/FUSION_GLM>}"
DIR="CASES/FUSION_GLM/$TOPIC"
: "${GLM_API_KEY:=unused}" # not needed here; kept for consistency

PY="$(cd "$(dirname "$0")/.." && pwd)/.venv/bin/python"

cd "$DIR"
rm -rf final_hd
mkdir -p final_hd

for code in section_*.py; do
  section="${code%.py}"
  i="${section#section_}"
  scene="Section${i}Scene"   # section_1 -> Section1Scene
  echo "[render-final] $code -> $scene (1080p60)"
  "$PY" -m manim -qh "$code" "$scene" --media_dir media_hd 2>&1 | tail -1
done

# build concat list in section order; paths relative to list file location
n=0
for code in section_*.py; do
  section="${code%.py}"
  i="${section#section_}"
  f="media_hd/videos/section_$i/1080p60/Section${i}Scene.mp4"
  if [ ! -f "$f" ]; then
    echo "[render-final] WARNING missing render output: $f" >&2
    exit 1
  fi
  echo "file '../$f'" >> final_hd/list.txt
  n=$((n+1))
done
echo "[render-final] $n sections in concat list"

# merge in section order (concat demuxer resolves relative paths against the list file dir)
ffmpeg -y -f concat -safe 0 -i final_hd/list.txt -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p final_hd/full_hd.mp4
echo "[render-final] done: $DIR/final_hd/full_hd.mp4"
