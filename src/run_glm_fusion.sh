#!/usr/bin/env sh
set -eu

cd "$(dirname "$0")"
export PYTHONPATH="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="$(cd "$(dirname "$0")/.." && pwd)/.venv/bin:$PATH"

# GLM endpoint (OpenAI protocol via LiteLLM). Key comes from env, never stored here.
: "${GLM_API_KEY:?Set GLM_API_KEY before running}"
export CLAUDE_BASE_URL="${CLAUDE_BASE_URL:-https://47.104.200.186/v1}"
export CLAUDE_API_KEY="$GLM_API_KEY"
export CLAUDE_MODEL="${CLAUDE_MODEL:-glm-5.3-flash}"

PY="$(dirname "$0")/../.venv/bin/python"

API="glm"
FOLDER_PREFIX="FUSION"

MAX_CODE_TOKEN_LENGTH=10000
MAX_FIX_BUG_TRIES=10
MAX_REGENERATE_TRIES=10
MAX_FEEDBACK_GEN_CODE_TRIES=3
MAX_MLLM_FIX_BUGS_TRIES=3

# Video style: explainer (default) or promo (Cinetic Studio treatment).
# See prompts/stage3.py for what each style changes.
export C2V_STYLE="${C2V_STYLE:-explainer}"

# NOTE: --use_assets still needs IconFinder (off). Critic runs on GLM vision now.
exec "$PY" agent.py \
  --API "$API" \
  --folder_prefix "$FOLDER_PREFIX" \
  --use_feedback \
  --no_assets \
  --max_code_token_length "$MAX_CODE_TOKEN_LENGTH" \
  --max_fix_bug_tries "$MAX_FIX_BUG_TRIES" \
  --max_regenerate_tries "$MAX_REGENERATE_TRIES" \
  --max_feedback_gen_code_tries "$MAX_FEEDBACK_GEN_CODE_TRIES" \
  --max_mllm_fix_bugs_tries "$MAX_MLLM_FIX_BUGS_TRIES" \
  --no_parallel \
  "$@"
