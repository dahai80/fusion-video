from .direction import brief_rules, direction, treatment


def get_prompt1_outline(knowledge_point, duration=None, reference_image_path=None, style=None):
    style = style or treatment(knowledge_point)
    length = "2-4 short beats" if style == "promo" else "3-5 concise visual beats"
    if duration:
        length = f"about {duration} minutes"
    ref = "Use the supplied reference for the main visual relationship." if reference_image_path else ""
    return f"""Plan a film for the following brief:
{knowledge_point}

{direction(style)}
{ref}
Default only if no length or count is specified: {length}. Each section needs a
distinct visible event. Name the event in a short title, describe what happens to the
subject, and carry the same example forward. Keep supplied numbers and units verbatim.
Preserve the exact order and direction of each operation in the brief. When two observations
are given without a causal link, keep them separate and leave the cause unknown.
{brief_rules(knowledge_point)}
No section numbers in titles. IDs must be section_1, section_2, ... in order.
Return JSON only, following this structure:
{{"topic":"...", "target_audience":"...", "sections":[
  {{"id":"section_1", "title":"...", "content":"...", "example":"..."}}
]}}"""


def get_prompt_beats(brief):
    import re

    from .direction import requested_count

    count = requested_count(brief)
    if re.search(r"[\u4e00-\u9fff]", brief) and not re.search(r"英文|英语|in English", brief, re.IGNORECASE):
        return f"""将下面的内容按原意和原顺序拆为{count or "2至4"}个镜头。只输出JSON数组，每个镜头有三个字段：
"title"：这一镜发生了什么，不超过12个汉字。
"objects"：这一镜的关键物件名称数组，按出现顺序，使用原文的2到4个短名词。
"action"：用一句中文说明物件如何变化。不得添加原文没有的数字、原因或结论。
原文：{brief}
请直接输出{count or "2至4"}个镜头的JSON数组，中文。"""
    return f"""Split the following brief into {count or "2 to 4"} shots in the original order.
Return only a JSON array. Each object has three fields:
"title": a short action title.
"objects": an array of 2 to 4 short nouns from the brief in order of appearance.
"action": describe the change in one sentence. Do not add numbers or claims.
Brief: {brief}
Return only the array of {count or "2 to 4"} shots."""
