from .direction import direction, treatment


def get_prompt4_layout_feedback(section, position_table, style=None):
    return f"""Review the sampled frames of a Manim CE 0.19 scene in chronological order.
{direction(style or treatment())}
Intended result: {section.title}
Narration (off-screen): {section.lecture_lines}
Visible actions: {section.animations}
Placements in code: {position_table}

The A1-F6 grid spans the full frame below the title. No lecture column is required.
Check clipping, collisions, disappearing or duplicate text, weak contrast, tiny subjects,
incorrect units or visual direction, and ambiguous changes. Fix only defects evident in the
frames. Do not infer playback smoothness, speed or exact timings from sparse samples.
Give at most 3 specific corrections. Cite a frame and the object for each. Keep supplied
values, direction of travel and the meaning of the example. If no issues return false
and an empty list. Return only JSON in this shape:
{{"layout":{{"has_issues":true,"improvements":[{{"problem":"...","solution":"..."}}]}}}}
"""


def get_feedback_list_prefix(feedback_improvements):
    return "\n".join(f"- {item}" for item in feedback_improvements)


def get_feedback_improve_code(feedback, code):
    return f"""Correct only these visible issues in the Manim CE 0.19 subclass.
{feedback}
Preserve the class name, all claims, units, object continuity and full-frame composition.
TeachingScene is supplied. Use self.ink, self.muted and self.accent on self.bg.
Keep narration off-screen. Return just the complete corrected subclass, no imports.
{code}
"""


def get_feedback_revise_labels(section, feedback):
    return f"""A directed shot uses a fixed layout. Apply only the text corrections supported by
the review. Shorten crowded wording without changing facts, numbers, language, ranges,
units, order, or direction. Do not introduce new claims. If no wording change will
address the issue, return an empty JSON object.
Title: {section.title}
Shot: {section.visual}
Review: {feedback}
Return only JSON with the changed fields. Allowed keys: "title", "labels" (same number
of labels in the same order, route or layers only), "detail" (focus only).
"""
