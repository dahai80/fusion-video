---
name: fusion-video
description: Generate educational explainer or promo-style videos from a topic with LLM-written Manim animations, then finish them with narration, BGM, foley, motion titles and deterministic QA. Use for producing short tech-explainer or brand-promo films, 1080p re-renders, delivery QA (LUFS, dead air, decode errors) and intro/outro stingers.
license: Apache-2.0
---

# Fusion Video Studio

Produce a finished film from a topic: LLM agents write Manim code per
section, render locally, then a deterministic tooling layer (fvtools)
reviews, scores and titles it. Two director treatments are built in.

## Choose the treatment

- **Explainer** (default): rich labeled diagrams, pseudo-3D layered
  cards, animated charts. 3Blue1Brown / Apple keynote energy. For
  tutorials, architecture walkthroughs, longer-form teaching.
- **Promo**: kinetic typography, graphic wipe/occlusion transitions,
  max 2 focal elements, first-2-seconds hook, clean still ending.
  Short brand-film energy. For launches, feature announcements,
  channel intros. Distilled from Cinetic Studio craft rules.

Both share director rules: readable windows, cut-the-repeat, one
visual rule per section, type-in-motion, end-on-a-still.

## Full pipeline (LLM + render)

```sh
cd src
C2V_STYLE=explainer|promo GLM_API_KEY=<key> sh run_glm_fusion.sh \
  --knowledge_point "Topic here"
```

Any OpenAI-compatible chat endpoint works (set `CLAUDE_BASE_URL`,
`CLAUDE_MODEL`). Output: `src/CASES/<prefix>_<model>/<topic>/` with
section codes, outline, storyboard and the merged mp4. The pipeline
resumes: existing outline/storyboard/code files are reused.

## 1080p re-render (no LLM calls)

```sh
sh src/render_final.sh <topic-dir-name-under-CASES/FUSION_GLM>
```

Re-renders every section at 1080p60 from the existing code and merges
into `final_hd/full_hd.mp4`. Requires only the render venv.

## Deterministic QA (run before calling anything done)

```sh
cd src && python -m fvtools.review <video.mp4> [--min-lufs -17 --max-lufs -14]
```

Checks: stream properties, decode errors, dead air (frozen frames),
scene cuts, loudness (integrated LUFS + true peak, targets -16 LUFS /
-1.5 dBTP). Prints a JSON report; exit code 1 on FAIL. Never ship a
cut that has not passed review.

## Foley (zero-license sound effects)

```sh
python -m fvtools.foley in.mp4 out.mp4        # standalone
FOLEY=1 python scripts/dub_video.py           # or during dubbing
```

Whoosh/pop/rise/impact are synthesized with ffmpeg lavfi filters (no
downloaded samples, no attribution). Hits land on detected scene cuts
plus known section starts, mixed under narration and loudness-normalized.

## Narration + BGM

`scripts/dub_video.py` (in the fusion-strategy workspace) condenses
each section's script to fit its duration (~150 wpm), synthesizes
speech via a local Kokoro TTS endpoint, mixes a BGM bed and the foley
bed, normalizes to -16 LUFS and muxes. Set `DUB_SOURCE=<video.mp4>` to
pick the input; output is `<stem>-dubbed.mp4` next to it.

## Motion titles (skia, Manim-independent)

```sh
python -m fvtools.canvas_title "FUSION" "Local-first AI on Apple Silicon" -o title.mp4
python -m fvtools.canvas_title "Next: fusion-mlx" -o outro.mp4 --dark
```

Letter assembly + accent underline sweep, settling to a still. PNG
frames are piped straight to ffmpeg. Prepend/append these to the main
cut for a branded open and close.

## Kinetic helpers (for generated Manim code)

`TeachingScene` ships helpers the generated code must prefer over
hand-rolled motion: `wipe()`, `kinetic_reveal()`, `letters_assemble()`,
`focus_on()/unfocus()`, `handoff()`, `shadow_card()`, `count_up()`.
If a section fails to render, check the generated code for raw
equivalents of these before debugging anything else.

## Known pitfalls

- concat demuxer paths resolve relative to the **list file's directory**, not the cwd — use `file '../path'` entries.
- `sh script.sh` runs dash on macOS: no `${var^}` — construct names arithmetically.
- generated code may hit the token cap mid-statement (SyntaxError `'(' was never closed`): truncate at the last complete block and close `construct()` with `self.wait(0.5)`.
- `Square(side=...)` is invalid in Manim CE 0.19 — use `side_length`.
- fusion-mlx restarts can clear its API key (keydrift): restore from a `settings.json.bak-*` and restart the server before TTS.

## Tests

```sh
python -m pytest tests/test_fvtools.py
```
