# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`fusion-video` is Fusion's video generation engine — a fork of [showlab/Code2Video](https://github.com/showlab/Code2Video) (MIT). It generates educational videos by driving LLM agents (Planner / Coder / Critic) to write and render [Manim](https://www.manim.community/) (Community v0.19) scenes. It is an independent git repo inside the Fusion monorepo (`/Users/dahai/fusion`); commit/branch/PR happen here, not at the monorepo root.

## Environment

This project does **not** use the monorepo root `.venv` — it has its own pinned venv (`.venv`, gitignored; on this machine it is a symlink to `/Users/dahai/harness/Code2Video/.venv`):

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r src/requirements.txt
```

System requirement: `ffmpeg` on PATH (video merging, Critic frame sampling).

## Running

Primary entry (Fusion path — GLM via any OpenAI-compatible endpoint):

```bash
cd src
GLM_API_KEY=<key> sh run_glm_fusion.sh --knowledge_point "Your topic here"
# optional: CLAUDE_BASE_URL (default https://47.104.200.186/v1), CLAUDE_MODEL (default glm-5.3-flash)
```

Output lands in `src/CASES/FUSION_<model>/<topic>/` — per-section mp4s plus a merged full video.

Other scripts:

- `src/run_agent_single.sh` — upstream single-topic run (`--API gpt-41`, uses `api_config.json`).
- `src/run_agent.sh` — upstream multi-topic batch run from `json_files/long_video_topics_list.json`.
- `src/eval_AES.py` / `src/eval_TQ.py` — paper evaluations (Aesthetic Score / Tool-use Quality); not part of the Fusion pipeline.

There are no unit tests and no linter configured. Verification = running the pipeline on one topic and confirming the merged mp4 renders.

## Architecture

### Pipeline (`src/agent.py` — `TeachingVideoAgent.GENERATE_VIDEO`)

1. `generate_outline()` — Planner: topic → `TeachingOutline` (JSON via `_parse_json`).
2. `generate_storyboard()` — sections with lecture lines + animation descriptions.
3. `generate_codes()` — Coder: per-section Manim code; on failure loops `debug_and_fix_code()` (up to `max_fix_bug_tries`) and can regenerate the section (`max_regenerate_tries`).
4. `render_all_sections()` — `manim` subprocess per section (`ProcessPoolExecutor` when `--parallel`).
5. Critic loop (`optimize_with_feedback`) — when `--use_feedback`: samples rendered-video frames, asks a vision model for layout/animation feedback, regenerates code (`feedback_rounds`).
6. `merge_videos()` — ffmpeg concat into the final mp4.

Batching lives in `run_Code2Video()`: topics are split into batches processed by `ProcessPoolExecutor` (spawn context — API config/keys are injected into workers to stay spawn-safe; keep that pattern when touching globals).

### Provider layer (`src/gpt_request.py`)

One function per provider. The Fusion fork's `glm` API choice is an alias: `get_api_and_output("glm")` returns `request_claude_token`, which reads `CLAUDE_BASE_URL` / `CLAUDE_API_KEY` / `CLAUDE_MODEL` from env — so any OpenAI-compatible chat endpoint works. Upstream providers (gpt-41, gpt-5, gpt-4o, o4mini, Gemini) are configured via `src/api_config.json` (gitignored placeholder committed).

Critic vision path: `request_glm_video_img()` extracts frames with ffmpeg and sends them as images to the vision endpoint, replacing upstream's Gemini-only video upload (`request_gemini_with_video` still exists but is unused in the Fusion path).

### Prompts (`prompts/` package)

`stage1` outline, `stage2` storyboard + asset placement, `stage3` Manim code generation, `stage4` feedback/layout prompts, `stage5` eval prompts. All imported via `prompts/__init__.py`. The stage-3 prompt carries the Fusion-specific style rules (accent palette, entrance/highlight animation variety, animated charts, grid-positioned 2D-only layout) — edit there, not in `agent.py`.

### Supporting modules

- `scope_refine.py` — scope/quality refinement logic for code generation retries (SR in the paper).
- `external_assets.py` — optional IconFinder icon stage (`--use_assets`; off by default in the Fusion path, needs `iconfinder.api_key` in `api_config.json`).
- `utils.py` — JSON parsing, manim import auto-prepend (generated code lacks `from manim import *`; it is prepended before execution — keep this when changing code generation).
- `json_files/` — topic lists and per-topic question banks for batch runs and evaluation.

## Conventions

- Comments, log messages, commits, and any GitHub artifacts: English only.
- No docstrings; 4-space indentation; include logging/print context for failures (existing code uses emoji-prefixed prints — match that style).
- `CASES/`, `media/`, `.venv`, `api_config.json`, and generated mp4s are gitignored — never commit them.
- Surgical changes only: this is a fork; keep upstream files recognizable so future upstream merges stay feasible. Fork-specific edits are documented in the README "Changes vs upstream" section — update it when the divergence grows.
