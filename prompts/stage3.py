import os


def get_prompt3_code(regenerate_note, section, base_class):
    return f"""
You are an expert Manim animator using Manim Community Edition v0.19.0. 
Please generate a high-quality Manim class based on the following teaching script.
{regenerate_note}

1. Basic Requirements:
- Use the provided TeachingScene base class without modification.
- Each lecture line must have a matching color with its corresponding animation elements.
- Lecture lines stay at fixed position/size, but color changes (set_color + Indicate/Flash highlights) are encouraged to emphasize the line currently being animated.
- Make every section VISUALLY RICH and dynamic, like a premium tech explainer channel (3Blue1Brown / Apple keynote style).

2. Visual Anchor System (MANDATORY):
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

3. POSITIONING METHODS:
- Point example: self.place_at_grid(obj, 'B2', scale_factor=0.8)
- Area example: self.place_in_area(obj, 'A1', 'C3', scale_factor=0.7)
- NEVER use .to_edge(), .move_to(), or manual positioning!

4. TEACHING CONTENT:
- Title: {section.title}
- Lecture Lines: {section.lecture_lines}
- Animation Description: {'; '.join(section.animations)}

5. STRUCTURE FOR CODE:
Use the following comment format to indicate which block corresponds to which line:
```python
# === Animation for Lecture Line 1 ===

6. EXAMPLE STRUCTURE:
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

7. MANDATORY CONSTRAINTS:
- Colors: the scene background is light sky-blue (#e0f2fe). Use dark slate (#0f172a / #334155) for text and strokes, with a coherent accent palette: violet (#7c3aed), emerald (#059669), sky blue (#0284c7), amber (#d97706). Keep every section consistent. Panel fills use white (#ffffff) or very light tints at 0.6-0.9 fill_opacity so they read as cards on the sky background.
- Visual richness (REQUIRED): every section must use at least 6 distinct entrance/highlight animations (Write, FadeIn with shift, GrowFromEdge, Create, Transform, Circumscribe, Indicate, Flash, Succession/LaggedStart for groups), plus at least one connecting or emphasis element (arrows with Create/AnimatedDrawOn, braces, surrounding RoundedRectangle panels, number lines, progress bars).
- Depth and dimension (REQUIRED, pseudo-3D on a 2D scene): give the composition layered depth:
  * stack layers as isometric-style offset cards (each layer shifted right+down from the one above) so a multi-tier architecture reads as a 3D stack;
  * fake drop shadows: place a dark-slate copy of a panel offset by (0.06, -0.06) behind it with fill_opacity 0.25 before the panel itself;
  * parallax: background elements move shorter distances than foreground ones (background .animate.scale(0.95) while foreground .animate.scale(1.1));
  * use .animate.rotate(angle, axis=[0,1,0]) card flips and GrowFromPoint with perspective-like scaling when introducing architecture layers;
  * zoom emphasis: briefly scale the active component 1.15x while dimming the rest to 0.4 opacity.
- Data visualization: when the content mentions numbers, comparisons, or speed/memory metrics, render them as animated bar charts or NumberLine/ValueTracker-driven counters instead of bare text.
- Motion: prefer continuous or sequenced motion so the right-side grid never sits static for more than ~3 seconds.
- Consistency: The lecture lines and title's size and position must remain unchanged (color emphasis allowed).
- Assets: If provided, MUST use the elements in the Animation Description formatted as [Asset: XXX/XXX.png] (abstract path).
- Simplicity: Avoid ThreeDScene/ThreeDAxes (pseudo-3D via the techniques above only) and external dependencies except for filenames in Animation Description; complex 2D compositions are fine.
"""


def get_regenerate_note(attempt, MAX_REGENERATE_TRIES):
    return f"""    
**IMPORTANT NOTE:** This is attempt {attempt}/{MAX_REGENERATE_TRIES} to generate working code.
The previous attempts failed to run correctly. Please:
1. Use only basic, well-tested Manim functions
2. Avoid complex animations that might cause errors
3. Use simple, reliable Manim patterns
"""
