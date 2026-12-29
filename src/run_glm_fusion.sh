#!/usr/bin/env sh
set -eu

SRC="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SRC/.." && pwd)"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
export PATH="$ROOT/.venv/bin:$PATH"

PY="$ROOT/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "Create the repository .venv and install src/requirements.txt first." >&2
  exit 1
fi
for tool in ffmpeg ffprobe; do
  command -v "$tool" >/dev/null || { echo "Install $tool and put it on PATH." >&2; exit 1; }
done
export C2V_QUALITY="${C2V_QUALITY:-qh}"
# One quoted brief is enough. Keep explicit source flags authoritative.
if [ "$#" -eq 1 ]; then
  case "$1" in
    -*) ;;
    *)
      if [ -n "${GLM_API_KEY:-}" ]; then
        set -- --directed-only --knowledge_point "$1"
      else
        set -- --local "$1"
      fi ;;
  esac
fi
FEEDBACK=--use_feedback
for arg in "$@"; do
  case "$arg" in
    --storyboard|--storyboard=*|--local|--local=*|--help|-h) exec "$PY" "$SRC/agent.py" --folder_prefix FUSION "$@" ;;
    --preview) FEEDBACK=--no_feedback ;;
  esac
done
cd "$SRC"

# GLM endpoint (OpenAI protocol via LiteLLM). Key comes from env, never stored here.
: "${GLM_API_KEY:?Set GLM_API_KEY before running}"
# Default to the local fusion-gateway so prompts and Critic frames stay on
# this machine; point CLAUDE_BASE_URL elsewhere only deliberately.
export CLAUDE_BASE_URL="${CLAUDE_BASE_URL:-http://127.0.0.1:11432/v1}"
export CLAUDE_API_KEY="$GLM_API_KEY"
export CLAUDE_MODEL="${CLAUDE_MODEL:-glm-5.3-flash}"

API="glm"
FOLDER_PREFIX="FUSION"

MAX_CODE_TOKEN_LENGTH=10000
MAX_FIX_BUG_TRIES=10
MAX_REGENERATE_TRIES=10
MAX_FEEDBACK_GEN_CODE_TRIES=3
MAX_MLLM_FIX_BUGS_TRIES=3

# Auto detects a launch/trailer brief. Explicit treatments still win.
export C2V_STYLE="${C2V_STYLE:-auto}"

# NOTE: --use_assets still needs IconFinder (off). Critic runs on GLM vision now.
exec "$PY" agent.py \
  --API "$API" \
  --folder_prefix "$FOLDER_PREFIX" \
  "$FEEDBACK" \
  --no_assets \
  --max_code_token_length "$MAX_CODE_TOKEN_LENGTH" \
  --max_fix_bug_tries "$MAX_FIX_BUG_TRIES" \
  --max_regenerate_tries "$MAX_REGENERATE_TRIES" \
  --max_feedback_gen_code_tries "$MAX_FEEDBACK_GEN_CODE_TRIES" \
  --max_mllm_fix_bugs_tries "$MAX_MLLM_FIX_BUGS_TRIES" \
  --no_parallel \
  "$@"
