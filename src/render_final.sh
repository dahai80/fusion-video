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
  scene="${section^}Scene"   # section_1 -> Section_1Scene
  scene="${scene//_/}"
  echo "[render-final] $code -> $scene (1080p60)"
  "$PY" -m manim -qh "$code" "$scene" --media_dir media_hd 2>&1 | tail -1
done

# collect rendered files
ls media_hd/videos/*/1080p60/*.mp4 media_hd/videos/1080p60/*.mp4 2>/dev/null | sort > final_hd/list.txt
: "$(wc -l < final_hd/list.txt) sections found"
cat final_hd/list.txt

# merge in section order (list.txt sorted lexicographically = section order for <=9 sections)
ffmpeg -y -f concat -safe 0 -i final_hd/list.txt -c:v libx264 -preset fast -pix_fmt yuv420p final_hd/full_hd.mp4
echo "[render-final] done: $DIR/final_hd/full_hd.mp4"
