# fusion-video

Fusion's generation engine for animated explainers and product demonstrations, based on [showlab/Code2Video](https://github.com/showlab/Code2Video) and Manim Community 0.19. [中文快速上手](README.zh-CN.md)

## Start with a sentence

After setup, give the generator one quoted brief. No animation settings are required.

```sh
sh src/run_glm_fusion.sh "Compare latency. First 480 ms, Repeat 320 ms, Cached 82 ms. Example data."
```

With `GLM_API_KEY` set, this shorthand uses the [configured model](#generate-from-a-brief) for structured direction. HD model runs also send sampled frames for review. Without a key it uses the local parser. Use `--local` for offline work even when a key is set.

The first run picks an action that explains the content. Run the same command again to see another interpretation. A latency comparison can start several timers together, isolate the difference by removing their common amount, or take readings on one dial. A delivery can follow a moving truck or show each handoff. Open the printed `index.html` to compare successful versions.

The model can also draw new subjects and animate individual parts. Try `sh src/run_glm_fusion.sh "The moon orbits the planet while the planet rotates slowly."` No template choice is needed. The offline planner can recover common motions from the brief. Use the [timeline example](examples/choreography.json) to see hinged movement, paper folding, collision repair and two ways to explain the same measurements.

## Start with a local preview

Install Python 3.12, FFmpeg (including ffprobe), and the system dependencies for Manim, Cairo and Pango. For Chinese labels, install PingFang SC, Noto Sans CJK SC or an equivalent supported CJK font. Run these commands from the repository root.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r src/requirements.txt
sh src/run_glm_fusion.sh --local "Show a request from phone to gateway to server." --preview
```

The local path renders supported actions without an API key, model calls, downloaded icons or model-written Python. Use `--local` with a short, explicit English or Chinese brief. For exact control, start from a storyboard such as [a transfer](examples/cache.json), [a comparison](examples/compare.json), [a product demo](examples/remote-promo.json) or [trends, shares and a feedback loop](examples/variety.json).

```sh
sh src/run_glm_fusion.sh --local "Compare latency. Baseline 180 ms, Optimized 96 ms. Example data." --preview
sh src/run_glm_fusion.sh --local "反馈闭环：采集 → 评估 → 训练 → 部署 → 采集。" --preview
sh src/run_glm_fusion.sh --local "展示时延趋势：一月 28 ms，二月 21 ms，三月 24 ms。示例数据。" --plan-only
```

Local planning recognizes specific actions, named measurements, layers and ordered processes. It does not interpret arbitrary prose. If the action is unclear, supply a board or use a model. Review the selected labels, units and order with `--plan-only` before a long render.

## Compare different ways to tell the same story

The model may describe what to watch for in a short `intent`, such as a handoff, a gap or a reveal. If it omits this hint, the renderer infers the action from the brief and the validated objects, units and events. It ranks only compatible actions. A duration can drive a stopwatch. A file size cannot. The [15-shot example](examples/techniques.json) leaves every decision to the generator.

```sh
sh src/run_glm_fusion.sh --preview --variations 3 --storyboard examples/techniques.json
sh src/run_glm_fusion.sh --preview --variations 3 --local "Phone -> Gateway -> [Search, Database] -> Server"
sh src/run_glm_fusion.sh --preview --variations 3 --local "A parcel moves from the warehouse via a truck to the shop."
```

Open the printed `index.preview.html` locally with its output directory intact. Pick a shot, play the alternatives together, scrub to the same relative point or compare their final frames. Choose your favorite for each shot. Return trips and automatically paired training/inference shots switch together. **Save storyboard** exports one combined JSON file for `sh src/run_glm_fusion.sh --storyboard <saved-file.json>`. The replay needs no model.

- **Run again** to rotate through different actions on unpinned structured shots. The first cut is in the topic directory. Later cuts use `variations/auto-2/`, `auto-3/` and so on. The rotation wraps when the most flexible shot runs out of compatible actions. Different placements of the same animation count once. Some facts have only one suitable action.
- **Keep a preview** by running the HD command for the same board next. It reuses the actual preview selection. Failed renders and `--plan-only` leave the position in `last_cut.json` unchanged. An automatic single shot can retry another compatible action if a layout check fails.
- **Repeat a cut** with `--seed 0` for the recommendation or another fixed seed for a reproducible alternative. Seeded runs have separate directories. Replay a saved storyboard to preserve individual decisions.
- **Get several cuts at once** with `--variations N`. One plan supplies N distinct combinations, including different layouts once the actions are exhausted. Compatible clips can be reused. A pinned shot or an explicit batch must pass as requested. The command reports the available count when N is too large.

| Task | Command |
| --- | --- |
| Validate a board without rendering | `sh src/run_glm_fusion.sh --plan-only --storyboard examples/compare.json` |
| Preview at 480p15 | `sh src/run_glm_fusion.sh --preview --storyboard examples/compare.json` |
| Export at 1080p60 | `sh src/run_glm_fusion.sh --storyboard examples/compare.json` |
| Render saved, trusted scene code at 1080p60 | `sh src/render_final.sh src/CASES/FUSION_LOCAL/0-compare--explainer` |

Edit a shot and rerun the same command. Unchanged directed shots reuse their checked video if the source, quality, review code and video digest still match. Previews use `*.preview.mp4` and separate reports. A failed render or an incomplete sequence leaves the previous merged movie in place.

## Generate from a brief

Set `GLM_API_KEY`, `CLAUDE_BASE_URL` and `CLAUDE_MODEL` in the environment for your OpenAI-compatible endpoint. Verify the endpoint before sending a brief. The Fusion shell defaults to its configured GLM endpoint. Keep credentials out of files in the repository.

```sh
sh src/run_glm_fusion.sh --preview --directed-only --knowledge_point "Compare latency. Baseline 180 ms, Optimized 96 ms. Example data."
sh src/run_glm_fusion.sh --plan-only --knowledge_point "Show a request going from phone to gateway to server."
```

`C2V_STYLE=auto` detects promotional briefs in Chinese and English. Override it with `explainer` or `promo`, or specify `style` in a local board. Both treatments keep the original sky-blue background (`#e0f2fe`). Promo shots prioritize product actions and use shorter holds. `C2V_QUALITY=ql` and `qh` select preview and HD quality. The Fusion wrapper defaults to HD.

The compact planner asks for titles, named objects and actions. For branching paths it can accept ordered events. Explicit measurements, route order and layer names in the brief take precedence. Other topics use the full storyboard planner. Use `--directed-only` to restrict both fresh and cached boards to structured shots. The renderer handles spacing, device artwork, timing and charts. Multiple variations always use this restriction. Vision feedback on rotating cuts and multiple takes is advisory so a reviewer cannot change their content independently.

Single-take model runs without that flag also support custom Manim scenes. This executes generated Python. Use trusted inputs and an isolated execution environment. The layout checks do not provide a sandbox. Both `--local` and `--storyboard` always disable custom scenes.

The HD wrapper enables vision feedback. Use `--no_feedback` for a text-only model. `--preview` skips vision feedback by default. Use `--use_feedback` to request it. A vision review sends sampled frames to the configured endpoint. IconFinder requires separate settings and is off by default.

## Author a timeline

Free direction is available in the ordinary single-brief workflow. The model can compose simultaneous changes, successive beats and multiple complete interpretations. To edit the result yourself, open the exported JSON. For a working comparison, run `sh src/run_glm_fusion.sh --preview --variations 2 --storyboard examples/choreography.json`.

```json
[
  {
    "title": "A signal crosses the sky",
    "kind": "stage",
    "labels": ["Beacon"],
    "design": {
      "art": {"Beacon": {
        "base": ["box", 50, 78, 32, 36, "blue"],
        "housing": ["oval", 50, 50, 53, 48, "ink"],
        "beam": ["polygon", [[50, 50], [96, 26], [96, 50]], "amber"],
        "lamp": ["oval", 50, 50, 17, 17, "paper"]
      }},
      "beats": [
        {"beam": {"pivot": [50, 50], "turn": -70}, "seconds": 1.5},
        {"Beacon": {"to": [73, 48], "via": [50, 5], "effect": "pulse"}}
      ]
    }
  }
]
```

- A stage has 1–6 unique actor names from the brief. Use `design` or an array of up to eight complete `designs`. Each has 1–16 ordered `beats`. A beat maps actor names to simultaneous moves. Its optional `seconds` is 0.25–4 and `ease` is smooth, linear, in or out. Omit stationary actors.
- The optional `start` and `size` maps set initial positions and relative sizes. The stage and each actor's own artwork use separate coordinates, both measured from the top left at 0,0 to the bottom right at 100,100. The renderer fits actual shapes and text within safe bounds.
- Use up to 32 layers per actor in back-to-front order. Shapes are box, oval, circle, triangle, diamond, ring or line followed by center x, y, width, height, palette role and optional clockwise degrees. A polygon takes 3–20 vertices and a color. Use `["symbol","parcel",50,50,24]` to include a stock object. Palette roles are ink, blue, teal, amber, coral, mint, violet, ice, paper and slate.
- Give each part a name as above or use a list of layers. One name can group multiple layers. Move a unique part by name, or use `{"Beacon":{"part":"beam","turn":45}}` to specify its owner. The exported storyboard resolves names to layer numbers for replay.
- Combine `to` or relative `by`, optional `via` with one or more Bézier controls, clockwise `turn`, `pivot`, `scale`, two-axis `stretch`, `opacity`, `color` and `effect`. Select one or more one-based layers with `part`. Use `parts` for independent changes to disjoint sets of layers. A polygon can animate its `vertices` with the same point count. See [validation rules and effects](src/fvtools/choreography.py).
- On a structured fact shot, interleave authored movements with up to three different compatible actions, such as `{"show":"clocks"}` then `{"show":"difference"}` for durations. If an insert has no fact view, the renderer adds one so the data or operation survives. A saved `composition.design` selects a timeline by its one-based index.

Before rendering, a visibility check discounts hidden layers, repeated swatches and bare strokes. The planner reserves captions and checks for intersections throughout each segment. It tries repositioning, separated paths or staggered motion before a cut. The scene then checks actual bounds on animated frames and the exporter inspects decoded footage. Repairs appear in the comparison page and `shot_checks` in the review JSON. Failed checks can trigger a conservative rebuild or a compatible alternate. A failed export preserves the prior film. The checks cover geometry and visible movement. Unfamiliar subjects may use symbolic artwork, so review the meaning as well.

## Write a storyboard

Save a JSON array, or wrap it in an object with `style` and `sections`. IDs default to `section_1`, `section_2` and so on, in order. The full form puts the visual fields inside `visual` and can include `lecture_lines` and `animations`. Narration cues stay off screen.

```json
[
  {"title":"Fetch the file","kind":"route","labels":["Phone","Gateway","Server"]},
  {"title":"Size on the wire","kind":"compare","labels":["Original","Packed"],"values":[1.5,0.6],"unit":"MB","illustrative":true}
]
```

Leave `composition` out for automatic direction. A saved board pins one of `composition.design`, `composition.technique` or `composition.layout`. Older layout pins still use their original renderer. For example, `"composition":{"technique":"clocks"}` requires a comparison in time units. The [motion registry](src/fvtools/motion.py) defines the compatibility rules. The table below lists the fixed layouts. Add `"composition":{"emphasis":"detail"}` alongside `visual` to prefer an overview, sequence, detail or result. Use `"composition":{"layout":"columns"}` to pin a compatible geometry. The [example storyboard](examples/compositions.json) combines a split, a focus change, a join, a measurement and a product interaction.

| Kind | Fields | Compatible layouts |
| --- | --- | --- |
| `stage` | `labels`, `design` or `designs` | Authored motion |
| `route` | 2–4 `labels` in travel order. Use `reverse: true` for right-to-left travel. | `track`, `weave`, `relay` |
| `scene` | 1–12 ordered `events` with 2–8 named participants and optional `icons` | `flow`, `weave`, `relay` |
| `compare` | 2–4 labels, matching nonnegative `values` and one `unit`. All marks use a shared zero and linear scale. | `bars`, `columns`, `tiles` |
| `trend` | 3–6 ordered, equally spaced labels and values, one unit | `area`, `columns`, `tiles` |
| `share` | 2–5 distinct labels, values totaling exactly 100, `unit: "%"`. Use `compare` for independent rates. | `ring`, `mosaic`, `ribbon` |
| `cycle` | 3–4 stages in order. The return to the first is automatic. | `loop`, `flow`, `relay` |
| `layers` | 2–4 labels, top to bottom | `stack`, `strata`, `cutaway` |
| `focus` | One `icon`, one short `detail`, optional `payload: "image"` | `closeup`, `hero`, `inspect` |
| `squares` | `legs` with two positive right-triangle leg lengths | `proof`, `dissection`, `balance` |

A `scene` can combine arbitrary transfers, splits, joins and changes of attention. Repeat names to reuse a station. For example, `{"from":"A","to":["B","C"]}`, `{"focus":"C"}` and `{"from":["B","C"],"to":"D"}` describe three events. Each transfer allows up to four participants on one side and one on the other. Use separate events for many-to-many paths. Set `icons` to a mapping such as `{"A":"gateway","B":"search"}` using the [subject catalog](src/fvtools/subjects.py). The renderer measures the objects and labels before routing the moving payload.

Routes and transfer events accept `data`, `image`, `document`, `parcel`, `screen` or `touch` as their `payload`. With `flow` or `weave`, set `composition.reveal` to `progressive` or `together` to control the entrance of stations.

All charts accept `illustrative: true` to mark example data. All-zero comparisons and trends display the shared zero without creating visible positive bars. Named measurements stay paired with their source labels where the brief explicitly links them.

## Inspect the output

Look in `src/CASES/FUSION_LOCAL/` or `src/CASES/FUSION_GLM/` under `<index>-<topic>--<style>/`. The output includes a normalized storyboard, standalone section code, per-section clips, the merged movie and a review report. The HD re-render script writes `final_hd/full_hd.mp4` and a separate review. The generated animation is silent unless audio is added in a separate finishing step.

- `composition.json` records the candidate actions and layouts, their scores, preferences and the selected cut. `selected_storyboard.json` lets you preview the plan. Multi-take plans are under `variations/` in `plans.json`. Reviewed takes have a shared `choices.json` and `index.html`. Automatic cuts share the page in the topic directory, grouped by content and quality. Preview names include `.preview`.
- `rendered_storyboard.json` records the accepted shots. A board containing only directed shots can be replayed through `--storyboard`.
- `review.json` reports video properties, per-shot checks, reuse, decode issues, empty or static runs, freezes and separate vision status. `PASS` refers to automated checks. Inspect `visual_review` for unavailable or unconfirmed feedback.
- If a shot fails, use its ID and diagnostic to shorten the label, separate the subjects, correct the unit, or divide a crowded sequence into more shots. A local board must supply its own facts. A generated chart checks values against the brief, with no implicit unit conversion.
- Layout checks cover reserved regions, measured typography and the bounds of visible Manim text at every animation update and hold. Separate pixel samples check the background and filled area away from the heading. Occlusion by arbitrary shapes, text baked into images and semantic errors can still escape detection. Inspect the final cut for timing and factual accuracy.

## Studio worker (fusion-site video studio)

`scripts/local-worker.sh` consumes the fusion-site `video_jobs` ledger:

- **teaching jobs** run the Code2Video pipeline with LLM calls through the
  local fusion-gateway (`:11432`, OpenAI-compatible, model from
  `FUSION_VIDEO_MODEL`, default `glm-5.3-flash`); the key comes from
  `FUSION_VIDEO_KEY` in `.worker.env` (gitignored) or the login shell.
- **marketing jobs** run the `cinetic-studio` skill through the
  `fusion-code` CLI. The skill is vendored at `skills/cinetic-studio/`
  (see `skills/VENDORED.md` for the upstream pin and update procedure) and
  synced into `~/.fusion-code/skills/` before each run — no external skill
  install is needed at runtime.
- Finished films are pushed to the private `dahai80/fusion-media` repo
  (`deliveries/<studio>/<jobId>.mp4`) and the job row is flipped to
  `delivered`; fusion-site streams them back through an authenticated
  proxy. The VPS holds no media.
- **Material uploads** (user request 2026-12-29): the studio sheet accepts
  up to 3 images (5MB each, magic-byte validated) via fusion-site
  `POST /api/video/uploads`. The worker copies them into the job workspace
  and uses them per studio: teaching jobs inject the absolute paths into
  the codegen prompts (`FUSION_VIDEO_MATERIALS`, used via `ImageMobject`);
  marketing jobs composite the first image onto the film's top-right
  corner with ffmpeg (deterministic, not delegated to the skill). Hard
  rule: both copies — workspace and site uploads — are deleted the moment
  the job reaches a terminal state; site-side orphans are swept after 24h.

The public showcase films (`sample/manifest.json` metadata stays here) have
their media in the same private repo under `showcase/` — `sample/video/*.mp4`
is intentionally empty in a fresh clone; fusion-site serves showcase media
through its public `/api/video/media/showcase/...` channel.

Run modes: `scripts/local-worker.sh` (poll loop) or `--once` (drain and exit).

A second instance can consume the PRODUCTION queue from the Mac while the
render engines stay local (the VPS cannot host manim/cinetic):
`FUSION_SITE_DB_SSH=host:/path/bench.db` routes every ledger query through
ssh+sudo, fetches/deletes material uploads over ssh, and rsyncs delivered
films into the production media cache so playback answers from disk.

## Changes vs upstream

- The Fusion entry point supports an OpenAI-compatible provider, optional vision feedback and optional assets. Compact plans can use the [visual library](prompts/shots.py) without a code-generation call. Custom scenes retain the Planner, Coder and Critic path.
- Directed shots use measured full-frame layouts, safe title and label regions, a shared visual vocabulary and a consistent background. Geometry and data are kept outside the text-only correction pass.
- Concurrent sections isolate Manim caches. Exports require all sections in storyboard order and a passing media check. Topic paths retain Unicode and separate treatments.

### fvtools: deterministic QA, foley, kinetic helpers, canvas titles

`src/fvtools/` adds the tooling layer (no LLM involved, all deterministic). Run the following modules from `src/` with the virtual environment activated.

- **`fvtools.review`** — delivery QA: stream properties, decode errors,
  dead-air detection (frozen frames), scene cuts, loudness (LUFS / true
  peak). Exit code 1 on FAIL, CI-ready.
  `python -m fvtools.review video.mp4`
- **`fvtools.sfx` + `fvtools.foley`** — zero-license foley: whoosh/pop/
  rise/impact synthesized with pure ffmpeg lavfi filters, placed on
  detected cuts + section starts, mixed under narration. All sounds are
  generated, not downloaded — no attribution needed.
  `python -m fvtools.foley in.mp4 out.mp4`
- **kinetic helpers on `TeachingScene`** — `wipe()`, `kinetic_reveal()`,
  `letters_assemble()`, `focus_on()/unfocus()`, `handoff()`,
  `shadow_card()`, `count_up()` — generated code calls these instead of
  hand-rolling motion, so promo-style kinetic typography renders reliably.
- **`fvtools.canvas_title`** — skia-based motion title renderer
  (intro/outro stingers, type rise and underline sweep), piped to
  ffmpeg with no temp files.
  `python -m fvtools.canvas_title "FUSION" "Local-first AI" -o title.mp4`
- **`fvtools.canvas_scene`** — skia segment renderer for lower thirds,
  stat cards and quote cards; cuts into the section pipeline like any
  other clip.
  `python -m fvtools.canvas_scene lower_third "fusion-mlx" "Local inference engine" -o lt.mp4 --dark`
- **`fvtools.deep`** — frame-level join inspection (black frames,
  flashes, frozen frames) and background color check.
  `python -m fvtools.deep video.mp4 --bg "#e0f2fe"`

Agent skill: [`skills/fusion-video`](skills/fusion-video/SKILL.md)
packages the whole pipeline as an installable coding-agent skill.

From the repository root, run `.venv/bin/python -m pip install pytest` and `.venv/bin/python -m pytest -q tests`. The suite includes real low-resolution Manim renders, FFmpeg and pixel-level assertions. It makes no model calls.

## License

Apache License 2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
Upstream Code2Video is MIT licensed; the original MIT license text is preserved in [LICENSE-MIT](LICENSE-MIT) as required by the upstream copyright notice.

---

# Code2Video: Video Generation via Code

<p align="right">
  <b>English</b> | <a href="./README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <b>Code2Video: A Code-centric Paradigm for Educational Video Generation</b>
<br>
以代码为中心的教学视频生成新范式
</p>
<video src="assets/video.mp4" width="600" controls>
  Your browser does not support the video tag.
</video>






<p align="center">
  <a href="https://chenyanzhe.page/">Yanzhe Chen*</a>,
  <a href="https://qhlin.me/">Kevin Qinghong Lin*</a>,
  <a href="https://scholar.google.com/citations?user=h1-3lSoAAAAJ&hl=en">Mike Zheng Shou</a> <br>
  Show Lab @ National University of Singapore
</p>


<p align="center">
  <a href="https://arxiv.org/abs/2510.01174">📄 Paper</a> &nbsp; | &nbsp;
  <a href="https://huggingface.co/papers/2510.01174">🤗 Daily Paper</a> &nbsp; | &nbsp;
  <a href="https://huggingface.co/datasets/YanzheChen/MMMC">🤗 Dataset</a> &nbsp; | &nbsp;
  <a href="https://showlab.github.io/Code2Video/">🌐 Project Website</a> &nbsp; | &nbsp;
  <a href="https://x.com/KevinQHLin/status/1974199353695941114">💬 X (Twitter)</a>
</p>

https://github.com/user-attachments/assets/d906423f-734a-41c9-b102-b113ad3b3c25



<!-- <p align="center">
<table>
  <thead>
    <tr>
      <th style="text-align: center;">Learning Topic</th>
      <th style="text-align: center;">Veo3</th>
      <th style="text-align: center;">Wan2.2</th>
      <th style="text-align: center;">Code2Video (Ours)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td style="text-align: center; vertical-align: middle;"><strong>Hanoi Problem</strong></td>
      <td style="text-align: center;">
        <img src="assets/videos/veo/Hanoi.gif">
      </td>
      <td style="text-align: center;">
        <img src="assets/videos/wan/Hanoi.gif">
      </td>
      <td style="text-align: center;">
        <img src="assets/videos/code2video/Hanoi_4K_SpeedUp.gif">
      </td>
    </tr>
    <tr>
      <td style="text-align: center; vertical-align: middle;"><strong>Large Language Model</strong></td>
      <td style="text-align: center;">
        <img src="assets/videos/veo/LLM.gif">
      </td>
      <td style="text-align: center;">
        <img src="assets/videos/wan/LLM.gif">
      </td>
      <td style="text-align: center;">
        <img src="assets/videos/code2video/LLM_speed.gif">
      </td>
    </tr>
    <tr>
      <td style="text-align: center; vertical-align: middle;"><strong>Pure Fourier Series</strong></td>
      <td style="text-align: center;">
        <img src="assets/videos/veo/fourier.gif">
      </td>
      <td style="text-align: center;">
        <img src="assets/videos/wan/fourier.gif">
      </td>
      <td style="text-align: center;">
        <img src="assets/videos/code2video/fourier_speed.gif">
      </td>
    </tr>
    </tbody>
</table>
</p> -->

<p align="center">
<table style="width: 90%; border-collapse: collapse; text-align: center; margin: auto;">
  <thead>
    <tr>
      <th style="text-align: center; padding: 8px;">Learning Topic</th>
      <th style="text-align: center; padding: 8px;">Veo3</th>
      <th style="text-align: center; padding: 8px;">Wan2.2</th>
      <th style="text-align: center; padding: 8px;">Code2Video (Ours)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td style="text-align: center; vertical-align: middle; font-weight: bold;">Hanoi Problem</td>
      <td>
        <div style="width: 320px; aspect-ratio: 16 / 9; overflow: hidden; margin: auto;">
          <img src="assets/videos/veo/Hanoi.gif" style="width: 100%; height: 100%; object-fit: cover;">
        </div>
      </td>
      <td>
        <div style="width: 320px; aspect-ratio: 16 / 9; overflow: hidden; margin: auto;">
          <img src="assets/videos/wan/Hanoi.gif" style="width: 100%; height: 100%; object-fit: cover;">
        </div>
      </td>
      <td>
        <div style="width: 320px; aspect-ratio: 16 / 9; overflow: hidden; margin: auto;">
          <img src="assets/videos/code2video/Hanoi_4K_SpeedUp.gif" style="width: 100%; height: 100%; object-fit: cover;">
        </div>
      </td>
    </tr>
    <tr>
      <td style="text-align: center; vertical-align: middle; font-weight: bold;">Large Language Model</td>
      <td>
        <div style="width: 320px; aspect-ratio: 16 / 9; overflow: hidden; margin: auto;">
          <img src="assets/videos/veo/LLM.gif" style="width: 100%; height: 100%; object-fit: cover;">
        </div>
      </td>
      <td>
        <div style="width: 320px; aspect-ratio: 16 / 9; overflow: hidden; margin: auto;">
          <img src="assets/videos/wan/LLM.gif" style="width: 100%; height: 100%; object-fit: cover;">
        </div>
      </td>
      <td>
        <div style="width: 320px; aspect-ratio: 16 / 9; overflow: hidden; margin: auto;">
          <img src="assets/videos/code2video/LLM_speed.gif" style="width: 100%; height: 100%; object-fit: cover;">
        </div>
      </td>
    </tr>
    <tr>
      <td style="text-align: center; vertical-align: middle; font-weight: bold;">Pure Fourier Series</td>
      <td>
        <div style="width: 320px; aspect-ratio: 16 / 9; overflow: hidden; margin: auto;">
          <img src="assets/videos/veo/fourier.gif" style="width: 100%; height: 100%; object-fit: cover;">
        </div>
      </td>
      <td>
        <div style="width: 320px; aspect-ratio: 16 / 9; overflow: hidden; margin: auto;">
          <img src="assets/videos/wan/fourier.gif" style="width: 100%; height: 100%; object-fit: cover;">
        </div>
      </td>
      <td>
        <div style="width: 320px; aspect-ratio: 16 / 9; overflow: hidden; margin: auto;">
          <img src="assets/videos/code2video/fourier_speed.gif" style="width: 100%; height: 100%; object-fit: cover;">
        </div>
      </td>
    </tr>
  </tbody>
</table>
</p>

---

## 🔥 Update
**Any contributions are welcome!**

- [x] `2026.08.23` Code2Video has reached 2000 stars!
- [x] `2026.05.01` Code2Video has been accepted to [ICML 2026](https://icml.cc/)!
- [x] `2025.11.06` We optimized `requirements.txt`, which resulted in an 80-90% reduction in installation time. Thanks to [daxiongshu](https://github.com/daxiongshu)!
- [x] `2025.10.11` Due to issues on [ICONFINDER](https://www.iconfinder.com/account/applications), we’ve updated Code2Video auto-collected icons at [MMMC](https://huggingface.co/datasets/YanzheChen/MMMC/tree/main/assets) as a temporary alternative.
- [x] `2025.10.06` We have updated the ground truth human-made videos and metadata for the [MMMC](https://huggingface.co/datasets/YanzheChen/MMMC) dataset.
- [x] `2025.10.03` Thanks @_akhaliq for sharing our work on [Twitter](https://x.com/_akhaliq/status/1974189217304780863)!
- [x] `2025.10.02` We release the [arXiv](https://arxiv.org/abs/2510.01174), [code](https://github.com/showlab/Code2Video) and [dataset](https://huggingface.co/datasets/YanzheChen/MMMC) .
- [x] `2025.09.22` Code2Video has been accepted to the **Deep Learning for Code ([DL4C](https://dl4c.github.io/)) Workshop at NeurIPS 2025**.


---

### Table of Contents
- [🌟 Overview](#-overview)
- [🚀 Quick Start: Code2Video](#-try-code2video)
  - [1. Requirements](#1-requirements)
  - [2. Configure LLM API Keys](#2-configure-llm-api-keys)
  - [3. Run Agents](#3-run-agents)
  - [4. Project Organization](#4-project-organization)
- [📊 Evaluation: MMMC](#-evaluation----mmmc)
- [🙏 Acknowledgements](#-acknowledgements)
- [📌 Citation](#-citation)

---

## 🌟 Overview

<p align="center">
  <img src="figures/first.png" alt="Overview" width="90%">
</p>

**Code2Video** is an **agentic, code-centric framework** that generates high-quality **educational videos** from knowledge points.  
Unlike pixel-based text-to-video models, our approach leverages executable **Manim code** to ensure **clarity, coherence, and reproducibility**.

**Key Features**:
- 🎬 **Code-Centric Paradigm** — executable code as the unified medium for both temporal sequencing and spatial organization of educational videos.
- 🤖 **Modular Tri-Agent Design** — Planner (storyboard expansion), Coder (debuggable code synthesis), and Critic (layout refinement with anchors) work together for structured generation.
- 📚 **MMMC Benchmark** — the first benchmark for code-driven video generation, covering 117 curated learning topics inspired by 3Blue1Brown, spanning diverse areas.
- 🧪 **Multi-Dimensional Evaluation** — systematic assessment on efficiency, aesthetics, and end-to-end knowledge transfer.

---

## 🚀 Try Code2Video

<p align="center">
  <img src="figures/approach.png" alt="Approach" width="85%">
</p>

### 1. Requirements

```bash
cd src/
pip install -r requirements.txt
````

Here is the [official installation guide](https://docs.manim.community/en/stable/installation.html) for [Manim Community v0.19.0](https://www.manim.community/), to help everyone correctly set up the environment.

### 2. Configure LLM API Keys

Fill in your **API credentials** in `api_config.json`.

* **LLM API**: 
  * Required for Planner & Coder.
  * Best Manim code quality achieved with **Claude-4-Opus**.
* **VLM API**:
  * Required for Planner Critic.
  * For layout and aesthetics optimization, provide **Gemini API key**.
  * Best quality achieved with **gemini-2.5-pro-preview-05-06**.

* **Visual Assets API**:

  * To enrich videos with icons, set `ICONFINDER_API_KEY` from [IconFinder](https://www.iconfinder.com/account/applications).

### 3. Run Agents

We provide two shell scripts for different generation modes:

#### (a) Any Query

Script: `run_agent_single.sh`

Generates a video from a single **knowledge point** specified in the script.

```bash
sh run_agent_single.sh --knowledge_point "Linear transformations and matrices"
```

**Important parameters inside `run_agent_single.sh`:**

* `API`: specify which LLM to use.
* `FOLDER_PREFIX`: output folder prefix (e.g., `TEST-single`).
* `KNOWLEDGE_POINT`: target concept, e.g. `"Linear transformations and matrices"`.

---

#### (b) Full Benchmark Mode

Script: `run_agent.sh`

Runs all (or a subset of) learning topics defined in `long_video_topics_list.json`.

```bash
sh run_agent.sh
```

**Important parameters inside `run_agent.sh`:**

* `API`: specify which LLM to use.
* `FOLDER_PREFIX`: name prefix for saving output folders (e.g., `TEST-LIST`).
* `MAX_CONCEPTS`: number of concepts to include (`-1` means all).
* `PARALLEL_GROUP_NUM`: number of groups to run in parallel.

### 4. Project Organization

A suggested directory structure:

```
src/
│── agent.py
│── run_agent.sh
│── run_agent_single.sh
│── api_config.json
│── ...
│
├── assets/
│   ├── icons/          #  downloaded visual assets cache via IconFinder API
│   └── reference/      # reference images
│
├── json_files/         # JSON-based topic lists & metadata
├── prompts/            # prompt templates for LLM calls
├── CASES/              # generated cases, organized by FOLDER_PREFIX
│   └── TEST-LIST/      # example multi-topic generation results
│   └── TEST-single/    # example single-topic generation results
```


---

## 📊 Evaluation -- MMMC

We evaluate along **three complementary dimensions**:

1. **Knowledge Transfer (TeachQuiz)**

   ```bash
   python3 eval_TQ.py
   ```

2. **Aesthetic & Structural Quality (AES)**

   ```bash
   python3 eval_AES.py
   ```

3. **Efficiency Metrics (During Video Creating)**

   * Token usage
   * Execution time


👉 More data and evaluation scripts are available at:
[HuggingFace: MMMC Benchmark](https://huggingface.co/datasets/YanzheChen/MMMC)

---

## 🙏 Acknowledgements

* Video data is sourced from the **[3Blue1Brown official lessons](https://www.3blue1brown.com/#lessons)** and **[Grant Sanderson](https://x.com/3blue1brown)**.
  These videos represent the **upper bound of clarity and aesthetics** in educational video design and inform our evaluation metrics.
* We thank all the **Show Lab @ NUS** members for support!
* This project builds upon open-source contributions from **Manim Community** and the broader AI research ecosystem.
* High-quality visual assets (icons) are provided by **[IconFinder](https://www.iconfinder.com/)** and  **[Icons8](https://icons8.com/icons)**, which were used to enrich the educational videos.


---

## 📌 Citation

If you find our work useful, please cite:

```bibtex
@misc{code2video,
      title={Code2Video: A Code-centric Paradigm for Educational Video Generation}, 
      author={Yanzhe Chen and Kevin Qinghong Lin and Mike Zheng Shou},
      year={2025},
      eprint={2510.01174},
      archivePrefix={arXiv},
      primaryClass={cs.CV},
      url={https://arxiv.org/abs/2510.01174}, 
}
```

If you like our project, please give us a star ⭐ on [GitHub](https://github.com/showlab/Code2Video) for the latest update!
[![Star History Chart](https://api.star-history.com/svg?repos=showlab/Code2Video&type=Date)](https://star-history.com/#showlab/Code2Video&Date)

## Sandboxed worker container

The site job queue accepts anonymous submissions, so the worker plane runs
in a container on deployments that face the internet — the container is the
blast-radius boundary for a malicious queued job:

```bash
cp docker/worker/worker.env.example docker/worker/worker.env  # set FUSION_VIDEO_KEY
docker build -f docker/worker/Dockerfile -t fusion-video-worker .
docker compose -f docker/worker/docker-compose.yml up -d
```

Only three things are mounted: the site sqlite ledger, the fusion-media
clone (git credentials stay on the host clone), and the job workspace.
Runs as non-root `worker`; prompts/frame egress defaults to the local
gateway. Python deps install from the Aliyun PyPI mirror; on networks
where that is unreachable, pass `--build-arg https_proxy=...`.
