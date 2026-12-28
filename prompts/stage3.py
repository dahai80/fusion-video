import re

from .direction import direction, treatment

# Adapted from the Cinetic motion design guidance (Leonxlnx/cinetic, MIT).
CRAFT_RULES = """
Open on an object doing something, not a title splash. Show a change of state.
Carry the same thing through the change. Keep one focus and a shared scale for comparisons.
Let labels travel with what they name. Give the viewer time to read them at rest.
Vary movement and holds according to meaning. Finish in a clear, settled state for about
one second. A viewer with the sound off should still see why the result follows.
"""


def get_prompt3_code(regenerate_note, section, base_class, style=None):
    scene = section.id.title().replace("_", "") + "Scene"
    hint = ""
    if re.search(r"勾股|直角三角形|pythagor|right triangle", str(section.animations) + section.title, re.IGNORECASE):
        hint = """For a right triangle with known legs, use self.show_leg_squares(a, b) directly
after setup_layout, with the two numeric leg lengths. It draws the triangle, the three
exact exterior squares and their area equation, animates and holds the result. This
is the complete action, no other text, drawings, play or wait are required."""
    return f"""Write one complete, runnable Manim Community v0.19.0 scene in Python.
{regenerate_note}
{direction(style or treatment())}
{CRAFT_RULES}
Subject: {section.title}
Spoken only: {section.lecture_lines!r}
Visible actions: {section.animations!r}

The full 16:9 canvas is yours. A1 to F6 span the WHOLE stage below the title.
Make the subject large. Build related objects in a VGroup at native scale, then use
self.place_in_area(group,'A1','F6') once. Use relative positioning inside the group.
Prefer Text and plain Unicode to LaTeX. Keep the original sky-blue background (#e0f2fe). Use self.ink for text, self.muted for context,
self.accent only for the active change. Keep untouched space below y=-2.8 for subtitles.
Use supplied assets only, and no external files for other sections.
Do not draw the narration, a second title, a whole-frame backdrop or a list of bullets.

TeachingScene is supplied at render time. Do NOT copy it. Helpers:
- self.setup_layout(title, lecture_lines) adds the title, initializes colors and grid.
- self.place_at_grid(obj, 'C3', scale_factor=1.0) and self.place_in_area(obj, 'A1', 'F6', scale_factor=1.0)
  return positioned objects. Use self.add(obj) or self.play(Create(obj)).
- self.focus_on(obj), self.unfocus(), self.handoff(old,new), self.kinetic_reveal(text,'B2')
  and self.count_up('B4',0,42,'ms') PLAY by themselves. Call directly, never inside self.play.
- Polygon takes positional vertices, e.g. Polygon(ORIGIN, 2*RIGHT, UP, color=self.ink).
  self.square_on_edge(a, b, color=self.accent) returns a square right of directed segment a to b.
  A method such as .move_to() or .next_to() must use .animate inside play.
- Use only 2D Scene methods. No file I/O, network, shell, eval, imports or markdown.
{hint}
Return only this subclass with real code in construct. Keep the exact class name.
class {scene}(TeachingScene):
    def construct(self):
        self.setup_layout({section.title!r}, {section.lecture_lines!r})
        # Implement the visible actions now.
        self.wait(1)
"""


def get_regenerate_note(attempt, MAX_REGENERATE_TRIES):
    return f"""Render attempt {attempt}/{MAX_REGENERATE_TRIES}. Simplify the failed construction.
Use filled, recognizable subjects with internal detail. Avoid bare lines, empty circles or text-only scenes."""
