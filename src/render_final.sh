#!/usr/bin/env sh
# Re-render an existing topic directory at 1080p60, without a model.
set -eu
: "${1:?usage: sh render_final.sh <topic-name-or-directory>}"
SRC="$(cd "$(dirname "$0")" && pwd)"
DIR="$1"
if [ ! -d "$DIR" ]; then
  DIR="$SRC/CASES/FUSION_GLM/$1"
fi
export PYTHONPATH="$SRC:$SRC/..${PYTHONPATH:+:$PYTHONPATH}"
exec "$SRC/../.venv/bin/python" -m fvtools.final "$DIR"
