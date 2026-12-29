---
name: fusion-video
description: Generate educational explainer or promo-style videos from a topic with LLM-written Manim animations, then finish them with narration, BGM, foley, motion titles and deterministic QA. Use for producing short tech-explainer or brand-promo films, 1080p re-renders, delivery QA (LUFS, dead air, decode errors) and intro/outro stingers.
license: Apache-2.0
---

# Fusion Video Studio

Produce a storyboard from a topic, preview locally, then render and inspect the complete video. Run the commands below from the repository root with the pinned environment installed.

## Start from the content

Use `C2V_STYLE=auto` by default. A product promo leads with an action. An explainer follows the object or causal change. Use `explainer` or `promo` for an explicit override. Both retain the original sky-blue background `#e0f2fe`.

- Start with the brief. Let the model draw actors and compose an original timeline for physical motion and new subjects. A `stage` uses 1–6 `labels` and `design.art`, `start`, `size` and `beats`. Put concurrent moves in one beat. Use local `part`, `parts` and `pivot` for joined components. Use `designs` for alternative interpretations. See [the timeline example](../../examples/choreography.json).
- For an actual transfer, use `route` in travel order. Keep mobile and desktop devices in place when motion reverses.
- For branching paths, joins, returns and focus changes, describe a `scene` with ordered `events`. Name participants consistently. Use arrays for parallel senders or receivers. Use `payload` to identify an image, document, parcel, screen stream, touch or data. See `examples/compositions.json`.
- For measurements, use `compare` with matching labels, values and one unit. Preserve example markers. Reject unsupported data.
- Use `trend` for 3–6 ordered categories. Use `share` for parts of a whole totaling exactly 100%. Keep independent rates on a shared scale in `compare`.
- For a repeating process use `cycle` with 3–4 distinct stages in order. The renderer closes the loop.
- For hierarchies, use `layers` in top-to-bottom order. For a product action, use `focus` and a supported subject. Set `payload` to `image` for a photo interaction.
- For areas on a right triangle, use `squares` with both leg lengths. Use custom Manim for other constructions only in a trusted execution environment.

## Preview and export

Start with one quoted brief, for example `sh src/run_glm_fusion.sh "A parcel moves from the warehouse via a truck to the shop."`. This uses structured model direction when `GLM_API_KEY` is configured and local recognition otherwise. Use `--local` to require offline operation. Keep the sky-blue background. Let the generator choose motion and layout. If useful, describe what changes in the shot and which relationship matters. A missing model intent is fine.

Repeat the same request for another compatible action. Automatic reruns keep previous versions on a comparison page in the topic directory. A preview followed by its HD render keeps the actual preview decisions. Use `--seed 0` to repeat the recommended cut. Leave `last_cut.json` in place. Only successful renders advance it. See `examples/techniques.json` for a board with no manual direction. For a choice of treatments run `--preview --variations 3` on a single brief or board. Use the local comparison page to choose shots and export the mixed JSON. Keep return trips and linked training/inference comparisons together. Use the saved JSON with `--storyboard` for HD. Inspect `shot_checks` for repairs and verify unfamiliar subjects visually. A saved shot may pin `composition.design`, `composition.technique` or `composition.layout`. Preserve these on replay. Use `composition.emphasis` for a softer preference of `overview`, `sequence`, `detail` or `result`. A seed reproduces a cut from a fixed plan.

```sh
sh src/run_glm_fusion.sh --preview --variations 3 --storyboard examples/compositions.json
sh src/run_glm_fusion.sh --preview --variations 3 --local "Phone -> Gateway -> [Search, Database] -> Server"
sh src/run_glm_fusion.sh --preview --local "Feedback loop: Collect -> Review -> Train -> Deploy"
sh src/run_glm_fusion.sh --preview --storyboard examples/variety.json
sh src/run_glm_fusion.sh --plan-only --storyboard examples/compare.json
sh src/run_glm_fusion.sh --preview --storyboard examples/remote-promo.json
sh src/run_glm_fusion.sh --storyboard examples/cache.json
```

These examples need no API key. Check the accepted storyboard, rendered shots and `review.preview.json` or `review.json` in `src/CASES/FUSION_LOCAL/`. Rerun the same board after editing a shot to reuse unchanged, checked renders. An incomplete run must preserve the previous export.

## Generate from a brief

Configure `GLM_API_KEY`, `CLAUDE_BASE_URL` and `CLAUDE_MODEL` for the intended endpoint. Verify the endpoint first. The HD wrapper uses vision feedback unless `--no_feedback` is supplied. Preview mode skips feedback by default.

```sh
sh src/run_glm_fusion.sh --preview --directed-only --knowledge_point "Show a request going from phone to gateway to server."
```

Use `--directed-only` to restrict a model to structured scenes and disable model-written Python. Multiple variations always use this mode. They share one content plan and treat vision feedback as advisory. Output goes under `src/CASES/FUSION_GLM/<index>-<topic>--<style>/`. Look at the sampled frames and check facts against the original request. A passing media verdict and a successful vision review are separate results. Structured shots in `rendered_storyboard.json` can be replayed through the local command. Generated code and direct Python re-renders require a trusted environment.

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

Type rise and accent underline sweep, settling to a still. PNG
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
python -m pytest -q tests
```
