import json

from .direction import brief_rules, direction, treatment
from .design import DESIGN_EN


def get_prompt2_storyboard(outline, reference_image_path=None, style=None, brief=""):
    style = style or treatment(brief)
    if isinstance(outline, dict):
        outline = json.dumps(outline, ensure_ascii=False)
    try:
        count = len(json.loads(outline)["sections"])
    except (ValueError, TypeError, KeyError):
        count = None
    ref = "Use the reference composition where appropriate." if reference_image_path else ""
    emphasis = (
        "PRODUCT PROMO: use at least one focus close-up of the actual product in action. "
        "Prefer focus for the first and final beat. Show an operating detail rather than an abstract benefit."
        if style == "promo"
        else "Prefer an explicit action or result in each title, using the key terms from the brief."
    )
    return f"""Direct this film as a sequence of full-frame scenes.
Brief: {brief}
Outline: {outline}
{direction(style)}
{emphasis}
{ref}

One scene per outline section, same order and IDs. Start mid-action. Use the following
visual forms when they express the actual content. Choose the form separately for each
scene. Repeat a form only for a meaningful comparison or a continuing action.
- stage: draw a subject and invent its motion. Supply 1–6 labels copied from the
  brief and a design. Choose this for new subjects and novel physical interactions.
  A design may also accompany any structured shot, with its facts kept intact.
{DESIGN_EN}
For existing data or process shots you may interleave authored beats with
{{"show":"clocks"}} then {{"show":"difference"}} for durations, or journey and
dispatch for a route. Only use compatible actions. Use "designs" for different
complete timelines of the same shot. Keep the given facts fixed across all of them.
- route: transfer or process in travel order. Give 2-4 short labels naming the stations.
  Each label names a physical or logical endpoint. Never put a verb such as send, sync,
  click or close between them. Data at rest is a focus shot, not a route. Desktop video
  flows from the computer to the viewer, while input flows in the reverse direction.
  Show the actual path, omit bypassed stations. For a second read or a return, keep
  following the same payload to its destination. Use "image" for photos, "document"
  for files, "parcel" for shipments, "screen" for desktop streams, "touch" for
  pointer input and "data" for requests or unspecified transfers.
- scene: compose a sequence of transfers and focus changes. Use this for split paths,
  shared stations, joins, or returns. Copy all 2–8 object names from the brief. Up to
  12 events, each with one sender or one receiver and at most four on the other side.
  Example shape: {{"kind":"scene","events":[{{"from":"A","to":["B","C"]}},
  {{"focus":"B"}},{{"from":["B","C"],"to":"D"}}]}}. A transfer can include payload.
  Keep the same name for the same object. Only show parallelism when specified.
- compare: 2-4 supplied nonnegative quantities with the same unit. Preserve the exact
  label/value pairing and unit from the brief. Never estimate missing values.
  Title: name only the metric or finding. Never repeat the numbers in the title.
  Fields: kind="compare", labels (string array), values (numeric array), unit (string).
  If the brief gives no numbers, never use compare.
- trend: only for change over time. Use 3-6 labels in supplied order, values and one
  unit. The labels are equally spaced categories. Use custom for irregular time scales.
- share: only for a complete breakdown. Give 2-5 distinct labels, nonnegative values
  adding to exactly 100, and unit="%". Never estimate missing categories, normalize
  the input or turn independent rates into parts of a whole.
- cycle: a repeating process or feedback loop. Give 3-4 distinct labels in order,
  omitting the final return to the first stage. Use route for one-way transfers.
- layers: a hierarchy or stack, 2-4 named layers from top to bottom. No time sequence.
  Use kind="layers" and an array of labels copied from the brief.
- focus: a close-up of one identifiable object doing its job. Pick one icon from
  screen, chip, disk, flash, server, database, gateway, cloud, phone, photo, code, document,
  network, tool, agent, training, inference, attention, water, rain. Use one concrete detail.
  Fields: kind="focus", icon (string), detail (one short phrase). Use phone or screen for
  a touch/click interaction, code for a code change, disk for a storage action. For a
  photo set payload="image". For other interactions compose a stage.
- squares: areas on a right triangle. Supply its two known leg lengths as legs=[a,b].\n- custom: use original Manim choreography for geometry, formulae, algorithms,
  or any idea that needs its own drawing. Shape: {{"kind":"custom"}}.

Keep positions inside design. For structured visuals you may add
an optional section-level "composition": {{"emphasis":"detail"}} next to "visual".
Use overview for relationships, sequence for the path, detail for a mechanism, result
for the outcome. You can also give each section an "intent": follow, parallel,
overview, duration, gap, change, parts, inside, action, return or proof. Choose
what the viewer should notice. Omit if unsure. The renderer directs the action.

Keep the title specific and readable (up to 14 CJK characters or 7 words), labels up to
7 CJK characters or 3 words. Write 1-3 short spoken lines per scene. Each line gets
a matching action describing the object, what changes, and where the eye lands.
For explainers, lead lecture_lines with one or two complementary short sentences (96 English characters or 48 Chinese characters total) for the left margin. Explain what changes, without repeating the title, labels or a previous takeaway. Remaining speech is narration only. No slide bullets, no hex colors, no camera moves while reading.
Use the brief's language, including labels. Do not copy the example content.
Use exactly one concise spoken sentence per action. Avoid meta commentary, redundant
paraphrases and technical assumptions. Words for a subject, action and result suffice.
Make the title state the visible result, not a topic heading. Preserve what travels and
what stays in place. Do not invent steps, measurements, or a reason for an observed change.
{brief_rules(brief, count)}
Return JSON only:
{{"sections":[{{"id":"section_1","title":"...","lecture_lines":["..."],
"animations":["..."],"visual":{{"kind":"..."}}}}]}}"""


def get_prompt_download_assets(storyboard_data):
    return f"""
Analyze this educational video storyboard and identify at most 4 different ESSENTIAL visual elements that MUST be represented with downloadable icons/images (not manually drawn shapes).

Content:
{storyboard_data}

Selection Criteria:
1. Only choose elements that appear in **introduction** or **application** sections, and that are:
   - Real-world, recognizable physical objects
   - Visually distinctive enough that a generic shape would not be sufficient
   - Concrete, not abstract concepts
2. Prioritize: specific animals, characters, vehicles, tools, devices, landmarks, everyday objects
3. IGNORE and NEVER include:
   - Abstract concepts (e.g., justice, communication)
   - Symbols or icons for ideas (e.g., letters, formulas, diagrams, trees in data structure)
   - Geometric shapes, arrows, or math-related visuals
   - Any object composed entirely of basic shapes without unique visual identity

Output format:
- Output ONLY the object keywords, each keyword must be one word, one per line, all lowercase, no numbering, no extra text.
"""


def get_prompt_place_assets(asset_mapping, animations_structure):
    return f"""
You need to enhance only the animations by incorporating downloaded assets where appropriate.

Asset list:
{asset_mapping}

Current Animations Data:
{animations_structure}

Instructions:
- For each animation, determine if any downloaded assets should be incorporated.
- Only choose the most relevant asset for the animation step that needs.
- Insert the **abstract path** of asset in the form: [Asset: XXX].
- CAN ONLY use the assets in **THE FIRST and THE LAST** sections.
- Keep the same structure: return an array with section_index, section_id, and enhanced animations.
- Only modify the animation descriptions to include asset references.
- Do not change section_index or section_id.

Return only the enhanced animations data as valid JSON array:
"""
