import os


# Cinetic-derived craft rules shared by all styles (distilled from
# Leonxlnx/cinetic SKILL.md + references, MIT).
CRAFT_RULES = """
2. DIRECTOR RULES (apply to every section, borrowed from professional motion design):
- FIRST TWO SECONDS: open this section with its single most distinctive action, consequence or question. Never open with a static title card or an empty grid.
- READABLE WINDOW: each label/number must stay still and unoccluded long enough to actually read (roughly 1 second per 3 words). Keep ONE clear focal read zone at any moment; never force the viewer to read two things at once.
- TYPE IN MOTION: make key words APPEAR AS PART OF the diagram (a word sliding out of the box it names, a number growing with the bar it counts). If a caption could be pasted on top of a finished illustration, integrate it into the motion instead.
- CUT THE REPEAT: once an idea has landed, do not re-demonstrate it. Transform the element into the next state (card flips, one shape morphs, the result becomes the next subject) instead of fading everything out and rebuilding.
- ONE VISUAL RULE: pick one coherent metaphor per section (e.g. pipeline = conveyor of cards, memory = stacked layers) and carry it through every animation in this section. Do not switch metaphor mid-section.
- MOVE THE EYE: guide attention with occlusion (new element covers old), contrasting travel (one thing moves fast, background drifts slow) and selective focus (active element scales to ~1.15x while the rest dims to ~0.4 opacity).
- VARY THE RHYTHM: alternate dense bursts (LaggedStart of several small moves) with a calm beat where one thing reads. Avoid uniform 2-second animation loops.
- END ON A STILL: finish every section by settling into a clean, readable final composition for the last ~1 second (no motion in the final beat).
- SILENT TEST: the animation must still communicate its point if the lecture lines were invisible. Show, do not label-only.
"""


EXPLAINER_RULES = """
- Built-in helpers available on TeachingScene (prefer them over hand-rolled equivalents): self.shadow_card(rect), self.focus_on(obj)/self.unfocus(), self.handoff(old, new), self.count_up(grid, a, b, unit).
- Visual richness (REQUIRED): every section must use at least 6 distinct entrance/highlight animations (Write, FadeIn with shift, GrowFromEdge, Create, Transform, Circumscribe, Indicate, Flash, Succession/LaggedStart for groups), plus at least one connecting or emphasis element (arrows with Create/AnimatedDrawOn, braces, surrounding RoundedRectangle panels, number lines, progress bars).
- Motion: prefer continuous or sequenced motion so the right-side grid never sits static for more than ~3 seconds.
- Consistency: The lecture lines and title's size and position must remain unchanged (color emphasis allowed).
- Assets: If provided, MUST use the elements in the Animation Description formatted as [Asset: XXX/XXX.png] (abstract path).
- Simplicity: Avoid ThreeDScene/ThreeDAxes (pseudo-3D via the techniques above only) and external dependencies except for filenames in Animation Description; complex 2D compositions are fine.
"""


PROMO_RULES = """
PROMO STYLE (Cinetic Studio treatment: short brand/launch film energy).
USE THE BUILT-IN KINETIC HELPERS on TeachingScene instead of hand-rolling
equivalent motion (they are guaranteed to render): self.wipe(color) for
transitions, self.kinetic_reveal(text, grid) for masked word reveals,
self.letters_assemble(text, grid) for staggered kinetic type,
self.focus_on(obj) / self.unfocus() for zoom emphasis,
self.handoff(old, new) for occlusion handoffs, self.shadow_card(rect)
for pseudo-3D cards, self.count_up(grid, a, b, unit) for animated counters:
- BIGGER, FEWER, BOLDER: at most 2 focal elements on screen at once. Titles/keywords rendered 1.5-2x larger than explainer style, one optically centered line, sans-serif, no giant headline stacks. Keyword-only on-screen text: compress each lecture line to its 2-4 key words for display.
- KINETIC TYPOGRAPHY (required at least twice per section): a keyword or number IS the animation -- letters assembling from moving parts, a word masked-revealed by a shape sweeping across it (use a Rectangle/Union as a mask via .animate or Succession), text scaling from small to hero size on the payoff beat, a stroke of the diagram drawing a letter.
- GRAPHIC TRANSITIONS (required: at least one between concepts): wipe via a full-screen accent-colored Rectangle sweeping across, cut-on-motion (end element exiting fast, next entering from same direction), or occlusion handoff (new card covers the old exactly where it sat).
- HIDE LABELS ON A SECOND READ: when re-showing a structure the viewer already saw, strip its labels and let the shapes alone carry it.
- HIGH CONTRAST ACCENTS: pure white panels on the sky background, one accent color dominating per section (pick from the palette below) used for the single most important element.
- PACE: quick and confident. No animation longer than ~2.5s before something changes. The final still (see director rules) is the only calm moment.
- Assets: if provided, use elements in the Animation Description formatted as [Asset: XXX/XXX.png].
- Consistency: lecture lines stay at fixed position/size (color emphasis allowed) so the narration stays anchored, but all other text is kinetic.
"""


def _visual_rules():
    if os.environ.get("C2V_STYLE", "explainer").strip().lower() == "promo":
        return "1. STYLE: " + PROMO_RULES
    return "1. STYLE: premium tech-explainer (3Blue1Brown / Apple keynote energy).\n" + EXPLAINER_RULES


def get_prompt3_code(regenerate_note, section, base_class):
    return f"""
You are an expert Manim animator using Manim Community Edition v0.19.0.
Please generate a high-quality Manim class based on the following teaching script.
{regenerate_note}

1. Basic Requirements:
- Use the provided TeachingScene base class without modification.
- Each lecture line must have a matching color with its corresponding animation elements.
- Lecture lines stay at fixed position/size, but color changes (set_color + Indicate/Flash highlights) are encouraged to emphasize the line currently being animated.

{_visual_rules()}

{CRAFT_RULES}
3. Visual Anchor System (MANDATORY):
- Use 6x6 grid system (A1-F6) for precise positioning.
- Pay attention to the positioning of elements to avoid occlusions (e.g., labels and formulas).
- All labels must be positioned within 1 grid unit of their corresponding objects
- Grid layout (right side only):
```
lecture |  A1  A2  A3  A4  A5  A6
        |  B1  B2  B3  B4  B5  B6
        |  C1  C2  C3  C4  C5  C6
        |  D1  D2  D3  D4  D5  D6
        |  E1  E2  E3  E4  E5  E6
        |  F1  F2  F3  F4  F5  F6
```

4. POSITIONING METHODS:
- Point example: self.place_at_grid(obj, 'B2', scale_factor=0.8)
- Area example: self.place_in_area(obj, 'A1', 'C3', scale_factor=0.7)
- NEVER use .to_edge(), .move_to(), or manual positioning!

5. TEACHING CONTENT:
- Title: {section.title}
- Lecture Lines: {section.lecture_lines}
- Animation Description: {'; '.join(section.animations)}

6. STRUCTURE FOR CODE:
Use the following comment format to indicate which block corresponds to which line:
```python
# === Animation for Lecture Line 1 ===

7. EXAMPLE STRUCTURE:
```python
from manim import *

{base_class}

class {section.id.title().replace('_', '')}Scene(TeachingScene):
    def construct(self):
        self.setup_layout("{section.title}", {section.lecture_lines})

        # rest of animation code
        # === Animation for Lecture Line 1 ===
        ...

        # === Animation for Lecture Line 2 ===
        ...
```

8. MANDATORY CONSTRAINTS:
- Colors: the scene background is light sky-blue (#e0f2fe). Use dark slate (#0f172a / #334155) for text and strokes, with a coherent accent palette: violet (#7c3aed), emerald (#059669), sky blue (#0284c7), amber (#d97706). Keep every section consistent. Panel fills use white (#ffffff) or very light tints at 0.6-0.9 fill_opacity so they read as cards on the sky background.
- Depth and dimension (REQUIRED, pseudo-3D on a 2D scene): give the composition layered depth:
  * stack layers as isometric-style offset cards (each layer shifted right+down from the one above) so a multi-tier architecture reads as a 3D stack;
  * fake drop shadows: place a dark-slate copy of a panel offset by (0.06, -0.06) behind it with fill_opacity 0.25 before the panel itself;
  * parallax: background elements move shorter distances than foreground ones (background .animate.scale(0.95) while foreground .animate.scale(1.1));
  * use .animate.rotate(angle, axis=[0,1,0]) card flips and GrowFromPoint with perspective-like scaling when introducing architecture layers;
  * zoom emphasis: briefly scale the active component 1.15x while dimming the rest to 0.4 opacity.
- Data visualization: when the content mentions numbers, comparisons, or speed/memory metrics, render them as animated bar charts or NumberLine/ValueTracker-driven counters instead of bare text.
"""


def get_regenerate_note(attempt, MAX_REGENERATE_TRIES):
    return f"""
**IMPORTANT NOTE:** This is attempt {attempt}/{MAX_REGENERATE_TRIES} to generate working code.
The previous attempts failed to run correctly. Please:
1. Use only basic, well-tested Manim functions
2. Avoid complex animations that might cause errors
3. Use simple, reliable Manim patterns
"""
